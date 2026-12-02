"""Read-only mailbox and file inventory for the desktop cockpit."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys

from spark_google_mcp import GoogleAccessError, GoogleReader, _id


def reader_for(service):
    entries = json.loads(os.environ.get("SPARK_MCP_SERVERS") or "{}")
    args = entries.get(service, {}).get("args", [])
    if "--cli" not in args or "--account" not in args:
        raise ValueError("Connect this Google service in Spark first.")
    return GoogleReader(args[args.index("--cli") + 1], args[args.index("--account") + 1])


def page(reader, service, query, token):
    params = {"pageToken": token} if token else {}
    if service == "gmail":
        params.update(userId="me", maxResults=12, includeSpamTrash=True,
                      fields="nextPageToken,messages(id)")
        if query:
            params["q"] = query
        result = reader._run(["gmail", "users", "messages", "list"], params)

        def metadata(row):
            ident = _id(row["id"])
            message = reader._run(["gmail", "users", "messages", "get"], {
                "userId": "me", "id": ident, "format": "metadata",
                "metadataHeaders": ["Subject", "From", "Date"],
                "fields": "payload(headers)",
            })
            headers = {item["name"].lower(): item["value"] for item in message.get("payload", {}).get("headers", [])}
            return {"id": ident, "label": headers.get("subject", "(No subject)")[:500],
                    "detail": " · ".join(headers.get(key, "")[:300] for key in ("from", "date")).strip(" ·")}

        with ThreadPoolExecutor(max_workers=4) as pool:
            nodes = list(pool.map(metadata, result.get("messages", [])))
        return {"nodes": nodes, "next": result.get("nextPageToken", "")}

    condition = "trashed = false"
    if query:
        literal = query.replace("\\", "\\\\").replace("'", "\\'")
        condition += " and name contains '" + literal + "'"
    params.update(q=condition, pageSize=50, corpora="allDrives", includeItemsFromAllDrives=True,
                  supportsAllDrives=True, fields="nextPageToken,incompleteSearch,files(id,name,mimeType,modifiedTime)")
    result = reader._run(["drive", "files", "list"], params)
    nodes = [{"id": row["id"], "label": row.get("name", "(Unnamed)")[:500],
              "detail": " · ".join(filter(None, (row.get("mimeType"), row.get("modifiedTime"))))}
             for row in result.get("files", [])]
    return {"nodes": nodes, "next": result.get("nextPageToken", ""), "partial": bool(result.get("incompleteSearch"))}


def attachments(reader, ident):
    fields = "partId,filename,mimeType,body(attachmentId,size)"
    projection = fields
    for _ in range(16):
        projection = fields + ",parts(" + projection + ")"
    result = reader._run(["gmail", "users", "messages", "get"], {
        "userId": "me", "id": _id(ident), "format": "full", "fields": "payload(" + projection + ")",
    })
    pending = [result.get("payload", {})]
    nodes = []
    while pending:
        part = pending.pop()
        pending.extend(reversed(part.get("parts", [])))
        if part.get("filename"):
            nodes.append({"id": part.get("partId", "") or str(len(nodes)), "label": part["filename"][:500],
                          "detail": part.get("mimeType", "")})
    return {"nodes": nodes}


def main(request):
    service = request["source"]
    if service not in ("gmail", "google-drive"):
        raise ValueError("Select Gmail or Google Drive.")
    reader = reader_for(service)
    identity = reader.read(service, "profile")
    if not identity.get("ok"):
        return {"error": identity.get("message", "Google authorization could not be verified.")}
    if service == "gmail" and request.get("id"):
        return attachments(reader, request["id"])
    return page(reader, service, request.get("query", ""), request.get("cursor", ""))


if __name__ == "__main__":
    try:
        output = main(json.loads(sys.argv[1]))
    except GoogleAccessError as error:
        output = {"error": str(error)}
    except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.TimeoutExpired):
        output = {"error": "Google inventory could not be read. Check the connection or try again."}
    print(json.dumps(output, ensure_ascii=True))
