import os
from pathlib import Path


class ObsidianIntegration:
    def __init__(self):
        self.vault = Path(os.path.expanduser(os.environ.get("SPARK_OBSIDIAN_VAULT", "~/Documents/Obsidian Vault")))

    def status(self):
        return {"enabled": self.vault.exists(), "vault": str(self.vault)}

    def snapshot(self, *, exclude_folders=()):
        root=self.vault.resolve()
        if not root.is_dir(): raise ValueError('Configured vault unavailable.')
        notes=[];scanned=0
        for path in root.rglob('*.md'):
            if path.relative_to(root).parts[0] in exclude_folders: continue
            scanned+=1
            if scanned>1000 or len(notes)>=100: break
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root): continue
            if path.stat().st_size>128_000: continue
            with path.open(encoding='utf-8',errors='replace') as stream: body=stream.read(4000)
            notes.append({'path':str(path.relative_to(root)),'name':path.stem,'text':body,'modified':path.stat().st_mtime})
        return {'ok':True,'source':'configured Obsidian vault','notes':notes,
                'limit':'Up to 100 notes; first 4,000 characters each; files up to 128 KB.','truncated':scanned>1000 or len(notes)>=100}

    def search(self, query, limit=20):
        results = []
        if not self.vault.exists() or not query:
            return results
        ql = query.lower()
        for p in self.vault.rglob("*.md"):
            if not p.is_file() or not p.resolve().is_relative_to(self.vault.resolve()):
                continue
            rel = str(p.relative_to(self.vault))
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
                if ql in rel.lower() or ql in text.lower():
                    results.append({"name": p.stem, "path": rel, "snippet": text[:240]})
                    if len(results) >= limit:
                        break
            except Exception:
                continue
        return results

    def read(self, path):
        from pathlib import PureWindowsPath

        if not isinstance(path, str) or not 1 <= len(path) <= 200:
            raise ValueError("Invalid note path")

        requested = Path(path)
        windows = PureWindowsPath(path)

        if (
            requested.is_absolute()
            or windows.drive
            or windows.root
            or ".." in windows.parts
            or ".." in requested.parts
        ):
            raise ValueError("forbidden")

        if requested.suffix.lower() not in ("", ".md"):
            raise ValueError("Only Markdown notes are supported")

        root = self.vault.resolve()

        if not root.is_dir():
            raise ValueError("Configured vault unavailable")

        if not requested.suffix:
            requested = requested.with_suffix(".md")

        target = (root / requested).resolve()

        if not target.is_relative_to(root):
            raise ValueError("forbidden")

        if not target.is_file() or target.suffix.lower() != ".md":
            raise ValueError("Note unavailable")

        with target.open("rb") as stream:
            data = stream.read(128001)

        if len(data) > 128000:
            raise ValueError("Note exceeds the read limit")

        return data.decode("utf-8", errors="replace")


obsidian = ObsidianIntegration()
