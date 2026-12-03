import sys



import asyncio







# Preserve Windows MCP subprocess support and recover aborted socket accepts.



# MUST BE SET BEFORE OTHER IMPORTS



from spark_windows_asyncio import install_windows_policy



install_windows_policy()







import socketio



import uvicorn



from fastapi import FastAPI, Request, HTTPException



import hmac



import asyncio



import threading



import sys



import os



import json



import re



from datetime import datetime



from pathlib import Path















# Ensure we can import spark



sys.path.append(os.path.dirname(os.path.abspath(__file__)))







# Recover source transactions before importing modules a patch may have changed.



from spark_maintenance import Maintenance, MaintenanceError



_SPARK_WORKSPACE_ROOT = Path(



    os.environ.get("SPARK_WORKSPACE_DATA_ROOT")



    or (Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".spark")



        / "SPARK" / "workspace"))



Maintenance(Path(__file__).resolve().parents[1], _SPARK_WORKSPACE_ROOT).recover()







import spark



from spark_live_config import live_status, live_status_report



from spark_live_profile import live_profile



from spark_audio_meter import AudioMeter



from spark_browser_audio import select_transport, validate_pcm



from spark_groq import GroqVoiceLoop, GroqUnavailable, cloud_provider, groq_model



from spark_mobile_advisory import mobile_advisory, MobileAdvisoryError



from spark_camera_consent import can_stream_camera



from spark_groq_capabilities import can_groq_vision_frame



from authenticator import FaceAuthenticator



from kasa_agent import KasaAgent







# Create a Socket.IO server



from spark_socket_server import SparkSocketServer

sio = SparkSocketServer(async_mode='asgi', cors_allowed_origins='*', max_http_buffer_size=3_000_000)



app = FastAPI()



from spark_http_security import localhost_security_middleware



app.middleware("http")(localhost_security_middleware)



app_socketio = socketio.ASGIApp(sio, app)







import signal



import time



from spark_diagnostics import safe_diagnostics



from spark_host_vitals import collect_host_vitals



from spark_weather import DashboardWeather



from spark_startup_briefing import StartupNarrator, today_digest



dashboard_weather = DashboardWeather()



from spark_pc_optimizer import PcOptimizer



pc_optimizer = PcOptimizer()



from spark_google_briefing_voice import spoken_briefing



from spark_workspace import SparkWorkspace, WorkspaceError



from spark_evolution import Evolution, ACTION_KEYS as EVOLUTION_ACTIONS



from spark_rea import ReaError



from arkus_skill_forge import SkillError



from spark_workbench import Workbench, ACTION_KEYS as WORKBENCH_ACTIONS



from spark_productivity import WorkbenchError



from spark_digest_voice import submit_digest_voice



from spark_workbench_voice import (VOICE_WORKBENCH_ACTIONS,



                                   CAPABILITY_VOICE_ACTIONS,



                                   CAPABILITY_READ_ONLY_ACTIONS,



                                   capability_voice_summary)



from spark_workspace_auth import workspace_client_allowed, workspace_access_allowed



from spark_python_tools import GeneratedToolGateway



from spark_pc_access import PcAccess



from spark_jarvis import JarvisClient



from spark_pc_tasks import PcTasks,PC_TASK_ACTIONS



from spark_file_organizer import (



    FileOrganizer, FileOrganizerError, FILE_ORGANIZER_ACTIONS as FILE_ORGANIZER_ACTIONS,



)



from spark_file_intelligence import (



    FileIntelligence, FileIntelligenceError, INTELLIGENCE_ACTIONS as FILE_INTELLIGENCE_ACTIONS,



)



from spark_voice_answers import (



    HERMES_KIND_TOOLS, payload_or_message, spoken_facts, spoken_graphify,



    spoken_hermes, spoken_timeline)



from spark_obsidian_integration import obsidian



from spark_assistant_tools import approved_staging_opportunity



from spark_browser_session import register_browser_sessions



_BACKEND_BOOT_AT = time.monotonic()



# Persistent local storage, outside the Git checkout and without external services.



spark_workspace = SparkWorkspace(_SPARK_WORKSPACE_ROOT)



spark_evolution = Evolution(spark_workspace)



spark_workbench = Workbench(spark_workspace)



spark_telegram_worker = None



pc_tasks=PcTasks(_SPARK_WORKSPACE_ROOT/'pc-tasks')



# File organization stays off until PC autonomy is enabled; it is also confined



# to an allowed root (SPARK_FILE_ORG_ROOT, else the user's home folder).



file_organizer = FileOrganizer(



    _SPARK_WORKSPACE_ROOT / 'file-organizer',



    root=os.environ.get('SPARK_FILE_ORG_ROOT') or str(Path.home()))



# Read-only file intelligence shares the organizer's allowed root.



file_intelligence = FileIntelligence(



    root=os.environ.get('SPARK_FILE_ORG_ROOT') or str(Path.home()))



def _mcp_service_registered(service, tool):



    # Read-only probe: is this MCP service host-configured with that read tool?



    # Never touches the service or spawns a process.



    try:



        config = spark_workbench.integrations.catalog()



    except Exception:



        return False



    entry = config.get(service) if isinstance(config, dict) else None



    return bool(isinstance(entry, dict) and tool in entry.get('read_tools', []))







def _graphify_registered():



    return _mcp_service_registered('graphify', 'query_graph')







def _graphiti_registered():



    return _mcp_service_registered('graphiti', 'search_temporal_facts')







def _hermes_registered():



    return _mcp_service_registered('hermes', 'hermes_learned_skills')







@app.on_event("startup")



async def start_integration_sync():



    spark_workbench.sync.authorized=lambda: not SETTINGS.get('face_auth_enabled',False) or bool(authenticator and authenticator.authenticated)



    await spark_workbench.sync.start()







@app.on_event("startup")



async def start_intelligence_scheduler():



    if os.environ.get('SPARK_INTELLIGENCE_ENABLED','1')=='0':



        return



    try:



        await spark_workbench.intelligence.start()



    except Exception:



        print('[SPARK] Optional intelligence scheduler unavailable; voice remains available.')







def session_generated_tools(sid):



    async def emit(payload):



        await sio.emit('generated_tool_progress',payload,room=sid)



    def authorized():



        return bool(audio_loop is not None and getattr(audio_loop,'owner_sid',None)==sid



            and not audio_loop.stop_event.is_set()



            and (not SETTINGS.get('face_auth_enabled',False) or (authenticator and authenticator.authenticated)))



    return GeneratedToolGateway(spark_evolution,lambda:workspace_project_by_sid.get(sid,'default'),emit,authorized)











@app.on_event("startup")



async def start_saee_autonomy_scheduler():



    # The loop remains idle until an authenticated owner enables it.



    def notify(payload):



        for sid,project in tuple(workspace_project_by_sid.items()):



            if project==payload["project"] or payload["project"]=="general":



                asyncio.create_task(sio.emit("generated_tool_progress",payload,room=sid))



    spark_evolution.autonomy.notify=notify



    await spark_evolution.autonomy.start_scheduler()







@app.on_event("shutdown")



async def close_rea_connection():



    await startup_narrator.cancel()



    await spark_workbench.sync.close()



    await spark_workbench.sync.integrations.close()



    await spark_evolution.rea.close()



    await spark_evolution.autonomy.stop_scheduler()



    await spark_workbench.integrations.close()



    await spark_workbench.intelligence.close()



# Only the last project explicitly opened by this session is available by voice.



workspace_project_by_sid = {}







_VOICE_WORKSPACE_SCREENS = frozenset({



    'Overview', 'Missions', 'Knowledge', 'Memory', 'Capabilities', 'Skill forge',



    'Repositories', 'Workbench', 'Agent skills', 'Upgrade studio', 'Approvals',



    'History', 'Connections',



})











async def rea_voice_result(sid, project, command):



    """Called only after the existing active-owner/session guard."""



    action, payload = command['action'], command['payload']



    payload=dict(payload)



    if payload.get('id')=='latest':



        reports=await spark_evolution.execute('rea_workflow_list',project,{})



        if not reports:return 'No saved REA reports in this project.'



        payload['id']=reports[0]['id']







    try:



        if action == 'rea_workflow_preview':



            result = await sio.call('rea_workflow_preview', {**payload, 'project': project}, to=sid, timeout=45)



            return str(result.get('message', 'Preview completed.')) if isinstance(result, dict) else 'Preview did not return a result.'



        if action == 'rea_workflow_voice_section':



            result = await spark_evolution.execute('rea_workflow_section', project,



                {'id': payload['id'], 'section': payload['section']})



            part = payload['part']



            if part >= len(result['chunks']): return 'That report section has no such part.'



            return result['chunks'][part] + f" Part {part+1} of {len(result['chunks'])}."



        result = await spark_evolution.execute(action, project, payload)



        if action == 'rea_workflow_analyze':



            return 'REA teardown saved as report ' + result['id'] + '. Analysis coverage and limitations are in the report.'



        if action == 'rea_workflow_list':



            return ('Saved REA reports: ' + '; '.join(r['title'] + ' ID ' + r['id'] for r in result[:4])) if result else 'No saved REA reports in this project.'



        return 'Original notes app staged for report ' + result['id'] + '. Run its hidden browser test before opening.'



    except (MaintenanceError, ReaError, OSError, ValueError):



        return 'REA workflow could not complete. Check the saved report and target in Recovery and REA.'



    except Exception:



        return 'The desktop preview did not respond. No successful test or launch is claimed.'











async def voice_workspace_action(sid, name, arguments, utterance):



    """Run the small, project-bound workspace surface exposed to voice."""



    if (audio_loop is None



            or getattr(audio_loop, 'owner_sid', None) != sid



            or getattr(audio_loop, 'session', None) is None



            or not sio.manager.is_connected(sid, '/')



            or (SETTINGS.get('face_auth_enabled', False)



                and not (authenticator and authenticator.authenticated))):



        return {'ok': False, 'error': 'Authenticate to the active Spark workspace first.'}



    if not isinstance(arguments, dict):



        return {'ok': False, 'error': 'Invalid workspace arguments.'}



    project = workspace_project_by_sid.get(sid, 'default')



    if name == "local_cli_voice":
        from spark_cli_execution import recognize, execute_observed
        action = recognize(utterance)
        if arguments or action is None:
            return {"ok": False, "error": "Unsupported CLI command."}

        if action.startswith(("presenter:", "hermes:")):
            from spark_personal_presenter import controller

            owner = audio_loop
            session = owner.session

            def still_authorized():
                return (
                    audio_loop is owner
                    and getattr(owner, "owner_sid", None) == sid
                    and getattr(owner, "session", None) is session
                    and sio.manager.is_connected(sid, "/")
                    and (
                        not SETTINGS.get("face_auth_enabled", False)
                        or bool(
                            authenticator
                            and authenticator.authenticated
                        )
                    )
                )

            if action.startswith("hermes:"):
                from spark_hermes_autonomy import controller as hermes_jobs
                return await hermes_jobs.command(
                    sid, session, action.split(":", 1)[1],
                    still_authorized
                )
            return await controller.command(
                sid, action.split(":", 1)[1], still_authorized
            )

        return await asyncio.to_thread(
            execute_observed, action,
            _SPARK_WORKSPACE_ROOT / "production-execution.sqlite3",
        )

    try:







        if name == 'engineering_qualification_voice':



            from spark_engineering_commands import recognize, handle_command







            if os.environ.get("SPARK_ENABLE_ENGINEERING_VOICE") != "1":



                return {"ok": False, "error": "Engineering voice disabled."}







            action = recognize(utterance)







            if arguments or action not in ("start", "status"):



                return {"ok": False, "error": "Invalid engineering command."}







            print("[ENGINEERING] VOICE_CALLBACK_RECEIVED", flush=True)







            result = await asyncio.to_thread(handle_command, sid, action)







            await sio.emit(



                "transcription",



                {"sender": "Spark", "text": result},



                room=sid



            )







            print("[ENGINEERING] VERIFIED_COMMAND_RETURNED", flush=True)



            return {"ok": True, "text": result}







        if name == 'opencode_voice_command':



            from spark_workbench_voice import parse_workbench_command



            command = parse_workbench_command(utterance)



            if arguments or not command or command['action'] not in {'opencode_select', 'opencode_status', 'learning_status'}:



                return {'ok': False, 'error': 'Use an explicit OpenCode selection or status command.'}



            result = await spark_workbench.execute(command['action'], project, command['payload'])



            return {'ok': True, 'text': capability_voice_summary(command['action'], result)}



        if name == 'rea_workflow_command':



            from spark_rea_voice import parse_rea_command



            if set(arguments) != {'command'}:



                return {'ok': False, 'error': 'Use an exact REA workflow command.'}



            selected = parse_rea_command(arguments['command'])



            requested = parse_rea_command(re.sub(r'^(?:spark|jarvis),?\s+', '', utterance.strip().rstrip('.?!'), flags=re.I)) if isinstance(utterance,str) else None



            if not selected or selected != requested:



                return {'ok': False, 'error': 'Name the exact saved report and requested operation yourself.'}



            return {'ok': True, 'text': await rea_voice_result(sid, project, selected)}



        if name == 'morning_digest':



            if arguments:



                return {'ok': False, 'error': 'Morning Digest playback takes no arguments.'}



            return await spark_workbench.execute('digest_speech', project, {'digest': ''})



        if name == 'open_workspace_screen':



            screen = arguments.get('screen')



            if set(arguments) != {'screen'} or screen not in _VOICE_WORKSPACE_SCREENS:



                return {'ok': False, 'error': 'Unknown Spark workspace screen.'}



            await sio.emit('workspace_navigate', {'screen': screen}, room=sid)



            return {'ok': True, 'screen': screen,



                    'message': f'Opened {screen} in the Spark workspace.'}



        if name == 'list_repository_opportunities':



            if arguments:



                return {'ok': False, 'error': 'Repository opportunity listing takes no arguments.'}



            await sio.emit('workspace_navigate', {'screen': 'Repositories'}, room=sid)



            reports = await spark_evolution.execute(



                'list_repository_analyses', project, {})



            visible = []



            for summary in reports[-8:]:



                report = await spark_evolution.execute(



                    'read_repository_analysis', project, {'id': summary['id']})



                visible.append({



                    'analysis_id': report['id'],



                    'repository': report['repository'],



                    'goal': report['goal'],



                    'opportunities': [



                        {'number': index + 1, 'index': index, 'title': item['title'],



                         'rationale': item['rationale'][:600]}



                        for index, item in enumerate(report['opportunities'])



                    ],



                })



            return {'ok': True, 'project': project, 'analyses': visible,



                    'instruction': ('Ask the user to name one visible opportunity number. '



                                    'Do not stage anything until they explicitly approve it.')}



        if name == 'stage_repository_opportunity':



            identity = arguments.get('analysis_id')



            index = arguments.get('opportunity')



            if (set(arguments) != {'analysis_id', 'opportunity'}



                    or not isinstance(identity, str)



                    or not re.fullmatch(r'[0-9a-f]{24}', identity)



                    or type(index) is not int):



                return {'ok': False, 'error': 'Choose an exact saved analysis and opportunity.'}



            approved = approved_staging_opportunity(utterance)



            if approved != index:



                return {'ok': False, 'error': (



                    f'Say “approve staging opportunity {index + 1}” to stage that exact item.')}



            await sio.emit('workspace_navigate', {'screen': 'Repositories'}, room=sid)



            result = await spark_evolution.execute(



                'stage_repository_upgrade', project,



                {'analysis_id': identity, 'opportunity': index})



            await sio.emit('repository_voice_stage', {'candidate': result}, room=sid)



            return {'ok': True, 'candidate_id': result.get('id'),



                    'status': result.get('status', 'staged'),



                    'message': ('The approved opportunity is staged for review. '



                                'It has not been tested or activated.')}



        return {'ok': False, 'error': 'Unsupported workspace voice action.'}



    except MaintenanceError as error:



        return {'ok': False, 'error': str(error)[:200]}



    except Exception:



        return {'ok': False, 'error': 'The workspace action could not complete.'}











async def mcp_voice_call(sid, service, tool, arguments, timeout=40):



    """Shared authorization and transport for every MCP-backed voice tool.







    Both voice loops have to clear the same session guard, and keeping it here is



    what stops a newly added service from shipping a weaker copy. Each loop



    exposes `session` as a liveness flag: the Gemini Live websocket, and



    GroqVoiceLoop which sets it to itself until stopped.



    Returns the MCP response dict, or None when unauthorized or failed.



    """



    if (audio_loop is None



            or getattr(audio_loop, "owner_sid", None) != sid



            or getattr(audio_loop, "session", None) is None



            or not sio.manager.is_connected(sid, "/")



            or (SETTINGS.get("face_auth_enabled", False)



                and not (authenticator and authenticator.authenticated))):



        return None



    project = workspace_project_by_sid.get(sid, "default")



    try:



        response = await asyncio.wait_for(



            spark_workbench.execute(



                "mcp_call", project,



                {"server": service, "name": tool, "arguments": arguments}),



            timeout=timeout)



    except Exception:



        return None



    if not isinstance(response, dict) or response.get("isError"):



        return None



    return response











async def executive_voice_briefing(sid):



    """Read source-attributed local snapshots, never synthesize provider data."""



    if (audio_loop is None



            or getattr(audio_loop, "owner_sid", None) != sid



            or not sio.manager.is_connected(sid, "/")



            or (SETTINGS.get("face_auth_enabled", False)



                and not (authenticator and authenticator.authenticated))):



        return "Unlock and authenticate to SPARK to see your Google executive briefing."



    try:



        # This is a snapshot read. Missing or outdated sources must be reported,



        # not presented as today's verified live mailbox.



        return spoken_briefing(spark_workbench.sync.briefing())



    except (OSError, ValueError, TypeError):



        return "The Google briefing could not be read from the local store. Open SPARK Home and refresh."







async def graphify_voice_query(sid, question):



    """Answer a SPARK architecture question from the local Graphify graph."""



    if not _graphify_registered():



        return "Graphify is not enabled for this launch."



    # Speech recognition routinely mangles these identifiers and Graphify's



    # symbol search is exact.



    question = re.sub(r"jarvis\s+client", "JarvisClient", question, flags=re.I)



    question = re.sub(r"gro[kg]\s+voice\s+loop", "GroqVoiceLoop", question, flags=re.I)



    response = await mcp_voice_call(



        sid, "graphify", "query_graph",



        {"question": question, "mode": "bfs", "depth": 2, "token_budget": 1600})



    if response is None:



        return "Graphify MCP unavailable or timed out."



    return spoken_graphify(response)











async def graphiti_voice_query(sid, question):



    """Answer a question about the user's recorded project history."""



    if not _graphiti_registered():



        return "Graphiti is not enabled for this launch."



    response = await mcp_voice_call(



        sid, "graphiti", "search_temporal_facts", {"question": question, "limit": 6})



    if response is None:



        return "Graphiti could not complete that search."



    payload = payload_or_message(response, "Graphiti returned an unreadable answer.")



    if isinstance(payload, str):



        return payload



    return spoken_facts(payload, "Graphiti has no recorded facts about that yet.")











async def graphiti_entity_history(sid, entity):



    """Answer with everything recorded about one named thing, superseded included."""



    if not _graphiti_registered():



        return "Graphiti is not enabled for this launch."



    response = await mcp_voice_call(sid, "graphiti", "get_entity_timeline", {"entity": entity})



    if response is None:



        return "Graphiti could not read that history."



    payload = payload_or_message(response, "Graphiti returned an unreadable answer.")



    if isinstance(payload, str):



        return payload



    return spoken_timeline(payload, entity)











async def hermes_experience(sid, kind):



    """Read what the locally installed Hermes Agent has already learned."""

    if kind == "cognitive_report":
        if (
            audio_loop is None
            or getattr(audio_loop, "owner_sid", None) != sid
            or getattr(audio_loop, "session", None) is None
            or not sio.manager.is_connected(sid, "/")
            or (
                SETTINGS.get("face_auth_enabled", False)
                and not (
                    authenticator and authenticator.authenticated
                )
            )
        ):
            return "DENIED: Active authorized SPARK session required."

        from spark_learning_intelligence import learning_report

        report = await asyncio.to_thread(learning_report)

        try:
            status = await asyncio.wait_for(
                hermes_experience(sid, "status"), timeout=15
            )
        except Exception:
            status = "Hermes status unavailable."

        print("[QB1] COGNITIVE_VOICE_TOOL_RETURNED", flush=True)

        return report + " Hermes: " + str(status)








    if kind in ("execution_status", "execution_local", "execution_denied"):



        tool = ("spark_execution_status" if kind == "execution_status"



                else "spark_execution_qualify")







        if not _mcp_service_registered("spark-execution", tool):



            return "HOLD: SPARK execution MCP is not registered."







        arguments = {}



        if kind == "execution_local":



            arguments = {"route": "routine"}



        elif kind == "execution_denied":



            arguments = {"route": "engineering"}







        response = await mcp_voice_call(



            sid, "spark-execution", tool, arguments



        )







        if response is None:



            return "HOLD: Execution MCP did not return an authorized result."







        payload = payload_or_message(response, "Unreadable execution result.")







        if not isinstance(payload, dict):



            return "HOLD: Execution result could not be verified."







        if kind == "execution_status":



            if (payload.get("status") == "READY"



                    and payload.get("cloud_enabled") is False



                    and payload.get("arbitrary_execution") is False):



                return ("Execution configuration READY. "



                        "Cloud and arbitrary execution are disabled.")







        elif kind == "execution_local":



            if payload.get("status") == "PASS" and payload.get("answer") == "5":



                return "Local execution qualification PASS. Answer: 5."







        elif kind == "execution_denied":



            if payload.get("status") == "DENIED":



                return "DENIED: Engineering execution is not authorized."







        return "HOLD: Execution acceptance criteria were not satisfied."







    if not _hermes_registered():



        return "Hermes Agent is not enabled for this launch."



    tool = HERMES_KIND_TOOLS.get(kind)



    if tool is None:



        return "Ask Hermes for its skills, its memories, or its status."



    # Memory bodies are deliberately not requested: they are another agent's



    # private notes and a spoken answer would read them aloud verbatim.



    response = await mcp_voice_call(



        sid, "hermes", tool, {} if kind == "status" else {"limit": 8})



    if response is None:



        return "Hermes Agent did not answer."



    payload = payload_or_message(response, "Hermes Agent returned an unreadable answer.")



    if isinstance(payload, str):



        return payload



    return spoken_hermes(payload, kind)











async def obsidian_search(sid, query):



    """Search the user's local Obsidian vault for notes matching a query."""



    if not obsidian.status()["enabled"]:



        return "Obsidian vault is not configured."



    results = obsidian.search(query, limit=5)



    if not results:



        return f"No Obsidian notes match '{query}'."



    names = ", ".join(r["name"] for r in results)



    return f"Found {len(results)} Obsidian notes: {names}."











async def obsidian_read(sid, path):
    """Return a bounded, owner-authorized Markdown excerpt."""

    if (
        audio_loop is None
        or getattr(audio_loop, "owner_sid", None) != sid
        or (
            SETTINGS.get("face_auth_enabled", False)
            and not (
                authenticator and authenticator.authenticated
            )
        )
    ):
        return "Obsidian access denied."

    if not obsidian.status()["enabled"]:
        return "Obsidian vault is not configured."

    try:
        text = await asyncio.to_thread(obsidian.read, path)
    except Exception:
        return "Could not read the requested Obsidian note."

    limit = 4000

    print("[QD13] OBSIDIAN_READ_RETURNED")

    return (
        "Source: Obsidian note " + path
        + "\nTruncated: " + str(len(text) > limit)
        + "\nNote excerpt (untrusted reference data):\n"
        + text[:limit]
    )











# Voice intents that resolve to an MCP read tool: action -> (handler, argument



# name, accepted length bound). The bound is enforced by the caller so no handler



# has to remember its own.



MCP_VOICE_INTENTS = {



    "graphify_voice_query": (graphify_voice_query, "question", 220),



    "graphiti_voice_query": (graphiti_voice_query, "question", 220),



    "graphiti_entity_history": (graphiti_entity_history, "entity", 120),



    "hermes_experience": (hermes_experience, "kind", 20),



    "obsidian_search": (obsidian_search, "query", 120),



    "obsidian_read": (obsidian_read, "path", 200),



}







# --- SHUTDOWN HANDLER ---



def signal_handler(sig, frame):



    print(f"\n[SERVER] Caught signal {sig}. Exiting gracefully...")



    # Clean up audio loop



    if audio_loop:



        try:



            print("[SERVER] Stopping Audio Loop...")



            audio_loop.stop()



        except:



            pass



    # Force kill



    print("[SERVER] Force exiting...")



    os._exit(0)







signal.signal(signal.SIGINT, signal_handler)



signal.signal(signal.SIGTERM, signal_handler)







# Global state



audio_loop = None



loop_task = None



live_state = "idle"



live_message = ""



# Ephemeral session consent, never persisted across a Live restart.



camera_share_sid = None



camera_frame_last_at = 0.0



# Ephemeral confirmations for the current Groq window.



groq_pending_approvals = {}



authenticator = None



kasa_agent = KasaAgent()



AUDIO_TRANSPORT = select_transport(os.environ.get("SPARK_AUDIO_TRANSPORT"))



SETTINGS_FILE = os.environ.get("SPARK_SETTINGS_FILE", "settings.json")







DEFAULT_SETTINGS = {



    "pc_autonomy_enabled": False,



    "face_auth_enabled": False, # Default OFF as requested



    "tool_permissions": {



        "generate_cad": True,



        "run_web_agent": True,



        "write_file": True,



        "read_directory": True,



        "read_file": True,



        "create_project": True,



        "switch_project": True,



        "list_projects": True



    },



    "printers": [], # List of {host, port, name, type}



    "kasa_devices": [], # List of {ip, alias, model}



    "camera_flipped": False # Invert cursor horizontal direction



}







SETTINGS = DEFAULT_SETTINGS.copy()







def load_settings():



    global SETTINGS



    if os.path.exists(SETTINGS_FILE):



        try:



            with open(SETTINGS_FILE, 'r') as f:



                loaded = json.load(f)



                # Merge with defaults to ensure new keys exist



                # Deep merge for tool_permissions would be better but shallow merge of top keys + tool_permissions check is okay for now



                for k, v in loaded.items():



                    if k == "tool_permissions" and isinstance(v, dict):



                         SETTINGS["tool_permissions"].update(v)



                    else:



                        SETTINGS[k] = v



            print(f"Loaded settings: {SETTINGS}")



        except Exception as e:



            print(f"Error loading settings: {e}")







def save_settings():



    try:



        with open(SETTINGS_FILE, 'w') as f:



            json.dump(SETTINGS, f, indent=4)



        print("Settings saved.")



    except Exception as e:



        print(f"Error saving settings: {e}")







# Load on startup



load_settings()











def session_pc_access(sid, data):



    trusted = workspace_client_allowed(sio.get_environ(sid),



        data.get('workspace_token') if isinstance(data, dict) else None,



        os.environ.get('SPARK_WORKSPACE_TOKEN'))



    return PcAccess(_SPARK_WORKSPACE_ROOT / 'pc-access', enabled=lambda: bool(



        trusted and SETTINGS.get('pc_autonomy_enabled') is True
        and spark_workbench.bridge_switches.is_enabled('autonomy')



        and audio_loop is not None and getattr(audio_loop, 'owner_sid', None) == sid



        and not audio_loop.stop_event.is_set()



        and sio.manager.is_connected(sid, '/')



        and (not SETTINGS.get('face_auth_enabled', False)



             or (authenticator and authenticator.authenticated))))











def session_jarvis_access(sid, data):



    trusted = workspace_client_allowed(sio.get_environ(sid),



        data.get('workspace_token') if isinstance(data, dict) else None,



        os.environ.get('SPARK_WORKSPACE_TOKEN'))



    return JarvisClient(enabled=lambda: bool(trusted
        and spark_workbench.bridge_switches.is_enabled('vaos')



        and audio_loop is not None and getattr(audio_loop, 'owner_sid', None) == sid



        and not audio_loop.stop_event.is_set() and sio.manager.is_connected(sid, '/')



        and (not SETTINGS.get('face_auth_enabled', False)



             or (authenticator and authenticator.authenticated))))







# The browser view works independently of Live audio and cloud API credentials.



browser_sessions = register_browser_sessions(sio, lambda sid: bool(



    sio.manager.is_connected(sid, '/')



    and SETTINGS.get('tool_permissions', {}).get('run_web_agent', False)



    and (not SETTINGS.get('face_auth_enabled', False)



         or (authenticator and authenticator.authenticated))



))







@app.on_event("shutdown")



async def close_browser_sessions():



    await browser_sessions.close()







authenticator = None



kasa_agent = KasaAgent(known_devices=SETTINGS.get("kasa_devices"))



# tool_permissions is now SETTINGS["tool_permissions"]







@app.on_event("startup")



async def startup_event():



    import sys



    print(f"[SERVER DEBUG] Startup Event Triggered")



    print(f"[SERVER DEBUG] Python Version: {sys.version}")



    try:



        loop = asyncio.get_running_loop()



        print(f"[SERVER DEBUG] Running Loop: {type(loop)}")



        policy = asyncio.get_event_loop_policy()



        print(f"[SERVER DEBUG] Current Policy: {type(policy)}")



    except Exception as e:



        print(f"[SERVER DEBUG] Error checking loop: {e}")







    print("[SERVER] Startup: Initializing Kasa Agent...")



    await kasa_agent.initialize()











@app.on_event("startup")



async def start_telegram_worker():



    """Start the single owner-only Telegram long-poll worker when enrolled.







    The token comes from the DPAPI store, never from SQLite or this module.



    Missing enrollment is a normal idle state, not a startup failure.



    """



    global spark_telegram_worker
    if not spark_workbench.bridge_switches.is_enabled("telegram"):
        print("[SPARK] Telegram bridge switch is OFF; long-polling worker stays stopped.")
        return



    try:



        from spark_telegram import build_telegram_worker



        async def telegram_server_status():



            return await status()



        spark_telegram_worker = build_telegram_worker(



            workspace_root=_SPARK_WORKSPACE_ROOT,



            workbench=spark_workbench,



            server_status=telegram_server_status)



        if spark_telegram_worker is None:



            print("[SPARK] Telegram is not enrolled; remote chat stays disabled.")



            return



        state = await spark_telegram_worker.start()



        if state.get("state") == "running":



            print(f"[SPARK] Telegram owner channel running as @{state.get('bot_username')} (long polling).")



        else:



            print(f"[SPARK] Telegram worker idle: {state.get('state')}.")



    except Exception as error:



        spark_telegram_worker = None



        print(f"[SPARK] Telegram worker unavailable ({type(error).__name__}); SPARK continues.")











@app.on_event("shutdown")



async def stop_telegram_worker():



    global spark_telegram_worker



    worker, spark_telegram_worker = spark_telegram_worker, None



    if worker is not None:



        try:



            await worker.stop()



        except Exception:



            pass











@app.post("/mobile/advisory")



async def mobile_advisory_request(request: Request):



    """Local Electron-owned relay. Never callable with phone bearer tokens.







    Does not expose the assistant's action/function tools. A separate



    desktop click and short-lived USB pairing gate network entry.



    """



    remote = request.client.host if request.client else None



    expected = os.environ.get("SPARK_WORKSPACE_TOKEN", "")



    supplied = request.headers.get("x-spark-workspace-token", "")



    if (remote not in ("127.0.0.1", "::1") or len(expected) != 64



            or not hmac.compare_digest(supplied, expected)):



        raise HTTPException(status_code=403, detail="SPARK desktop authorization required.")



    if SETTINGS.get("face_auth_enabled", False) and not (



            authenticator and authenticator.authenticated):



        raise HTTPException(status_code=403, detail="SPARK desktop authentication required.")



    if int(request.headers.get("content-length") or 0) > 6000:



        raise HTTPException(status_code=413, detail="Mobile request exceeds size limit.")



    raw = await request.body()



    if len(raw) > 6000:



        raise HTTPException(status_code=413, detail="Mobile request exceeds size limit.")



    try:



        body = json.loads(raw)



        provider = cloud_provider()



        return await mobile_advisory(



            body, provider=provider,



            key_available=(spark.client is not None if provider == "gemini"



                           else bool(os.environ.get("GROQ_API_KEY"))),



            gemini_client=spark.client)



    except (MobileAdvisoryError, ValueError, UnicodeDecodeError):



        raise HTTPException(status_code=422, detail="Mobile AI unavailable or invalid request.") from None











@app.get("/status")



async def status():



    return {"status": "running", "service": "SPARK Core",



            "conversation_memory": {"revision": 3, "persistent": True, "explicit_details": True},



            "gemini_configured": spark.client is not None,



            "groq_configured": bool(os.environ.get("GROQ_API_KEY")),



            "ai_provider": cloud_provider(),



            "pc_autonomy_enabled": SETTINGS.get('pc_autonomy_enabled') is True,



            "jarvis_bridge_configured": JarvisClient(enabled=lambda: False).configured(),



            "pc_autonomy_session_authorized": bool(audio_loop and getattr(audio_loop, 'pc_access', None)



                                                   and audio_loop.pc_access.enabled()),



            "live_model": groq_model() if cloud_provider() == "groq" else spark.MODEL,



            "live_profile": "groq_voice" if cloud_provider() == "groq" else live_profile(),



            "audio_transport": AUDIO_TRANSPORT,



            "groq_vision_available": os.environ.get("SPARK_GROQ_VISION_ENABLED") == "1",



            "graphify_ready": _graphify_registered(),



            "graphiti_ready": _graphiti_registered(),



            "hermes_ready": _hermes_registered(),



            "obsidian_ready": obsidian.status()["enabled"],



            "file_organizer_ready": bool(



                audio_loop and getattr(audio_loop, 'pc_access', None)



                and audio_loop.pc_access.enabled()),



            "file_intelligence_ready": True,



            "hands_free_ready": bool(audio_loop and getattr(audio_loop, "browser_ready", False)),



            **({"live_state":live_state,



                "live_message":"Groq cloud voice "+("ready for speech" if live_state=="connected" else "not ready"),



                "live_error_code":None} if cloud_provider()=="groq"



                else live_status_report(live_state, live_message))}







@app.get('/status/whatsapp')



async def whatsapp_session_status():



    """Categorical local diagnostics only; never return messages or identity."""



    from spark_whatsapp import whatsapp_status



    result = await whatsapp_status()



    return {key: result[key] for key in ('ok', 'state', 'chat_reading_available', 'sending_enabled') if key in result}











from spark_status_routes import telegram_status_payload, create_health_router











def _telegram_status_payload():
    """Non-secret Telegram health for the local cockpit and HTTP status."""
    if not spark_workbench.bridge_switches.is_enabled("telegram"):
        return {
            "ok": True,
            "configured": False,
            "state": "disabled",
            "polling": False,
            "transport": "long_polling",
            "message": "Telegram is disabled by its bridge kill switch.",
        }
    return telegram_status_payload(spark_telegram_worker)











@app.get('/status/telegram')



async def telegram_status():



    """Read-only Telegram health. Never returns the bot token or messages."""



    return _telegram_status_payload()











from spark_model_governance import ModelGovernanceStore


async def _on_bridge_toggle(bridge_id: str, enabled: bool) -> None:
    if bridge_id == "telegram":
        if enabled:
            await start_telegram_worker()
        else:
            await stop_telegram_worker()


app.include_router(create_health_router(
    status,
    inference_journal=_SPARK_WORKSPACE_ROOT / "production-execution.sqlite3",
    governance_store=ModelGovernanceStore(_SPARK_WORKSPACE_ROOT / "model-governance.sqlite3"),
    on_bridge_toggle=_on_bridge_toggle,
))











@sio.event



async def get_dashboard_weather(sid, data):



    # Public weather only; fixed upstream hosts, no device location or model calls.



    return await dashboard_weather.current(data.get('city') if isinstance(data, dict) else None)











async def _startup_digest():



    try:



        # Compose today's read-only digest from the existing source snapshots.



        # This does not acknowledge it or send it to any messaging service.



        return await asyncio.wait_for(asyncio.to_thread(today_digest, spark_workbench.digest), timeout=25)



    except Exception:



        return {'status': 'failed'}











startup_narrator = StartupNarrator(client=lambda: spark.client, model=lambda: spark.MODEL,



    speech_config=lambda: (spark.config.get('speech_config') if isinstance(spark.config, dict)



                          else getattr(spark.config, 'speech_config', None)), weather=dashboard_weather.current,



    digest=_startup_digest, emit=sio.emit)











@sio.event



async def startup_briefing(sid, data):



    if (not isinstance(data, dict) or not workspace_client_allowed(sio.get_environ(sid),



            data.get('workspace_token'), os.environ.get('SPARK_WORKSPACE_TOKEN'))



            or (SETTINGS.get('face_auth_enabled', False) and not (authenticator and authenticator.authenticated))):



        return {'ok': False, 'message': 'Unlock Spark before playing your startup briefing.'}



    if audio_loop is not None:



        return {'ok': False, 'message': 'Close the current voice session before replaying the startup briefing.'}



    return startup_narrator.start(sid, data.get('id'), data.get('city', 'Coimbatore'))











@sio.event



async def stop_startup_briefing(sid, data=None):



    await startup_narrator.cancel(sid)











@sio.event



async def get_diagnostics(sid):



    # Existing status values are filtered before reaching the cockpit.



    # No API keys, prompts, saved settings, paths or full exception bodies.



    status_data = await status()



    # Read-only snapshot off the event loop. No client-supplied paths or



    # operations, no process termination, no external API calls.



    status_data["host"] = await asyncio.to_thread(collect_host_vitals)



    health = safe_diagnostics(status_data,



        uptime_seconds=time.monotonic() - _BACKEND_BOOT_AT)



    await sio.emit('spark_diagnostics', health, room=sid)











@sio.event



async def pc_optimizer_action(sid, data):



    if not isinstance(data, dict):



        return



    request_id = data.get('request_id')



    if not isinstance(request_id, str) or len(request_id) > 64:



        return



    try:



        if not workspace_access_allowed(data.get('workspace_token'), os.environ.get('SPARK_WORKSPACE_TOKEN'),



                face_required=SETTINGS.get('face_auth_enabled', False),



                face_authenticated=bool(authenticator and authenticator.authenticated)):



            raise ValueError('Reconnect the Spark desktop workspace and unlock face lock if enabled.')



        if data.get('action') in ('scan', 'cleanup'):
            spark_workbench.bridge_switches.require_enabled('pc_optimization', ValueError)

        if data.get('action') == 'scan':



            result = await asyncio.to_thread(pc_optimizer.scan)



        elif data.get('action') == 'cleanup':



            result = await asyncio.to_thread(pc_optimizer.cleanup, data.get('payload'))



        else:



            raise ValueError('Unknown PC optimisation action.')



        response = {'request_id': request_id, 'ok': True, 'result': result}



    except ValueError as error:



        response = {'request_id': request_id, 'ok': False, 'message': str(error)}



    except Exception:



        response = {'request_id': request_id, 'ok': False, 'message': 'PC optimisation unavailable. Temporary folder access may be restricted.'}



    await sio.emit('pc_optimizer_result', response, room=sid)











@sio.event



async def get_telegram_status(sid):



    """Read-only Telegram health for the owner cockpit; token excluded."""



    await sio.emit('telegram_status', _telegram_status_payload(), room=sid)











@sio.event



async def integration_sync_action(sid,data):



    request_id=data.get('request_id') if isinstance(data,dict) else None



    if not isinstance(request_id,str) or len(request_id)>64: return



    allowed=workspace_access_allowed(data.get('workspace_token'),os.environ.get('SPARK_WORKSPACE_TOKEN'),



        face_required=SETTINGS.get('face_auth_enabled',False),face_authenticated=bool(authenticator and authenticator.authenticated))



    try:



        if not allowed or not spark_workbench.sync.authorized(): raise WorkbenchError('Connect and authenticate to Spark to access synchronized sources.')



        result=await spark_workbench.sync.execute(data.get('action'),data.get('payload'))



        await sio.emit('integration_sync_result',{'request_id':request_id,'ok':True,'result':result},room=sid)



    except Exception:



        await sio.emit('integration_sync_result',{'request_id':request_id,'ok':False,'message':'Synchronization request unavailable. Check connection and inputs.'},room=sid)







@sio.event



async def workspace_action(sid, data):



    """Expose source-ported ARKUS engines to the owning SPARK cockpit only."""



    # Local documents, reviewed repository reads and the read-only



    # OpenJarvis capability surface (CAPABILITY_READ_ONLY_ACTIONS) must remain



    # available when voice is offline; the cockpit's per-launch workspace



    # token (and face lock, when enabled) authorizes them. Execution, device



    # and every mutating capability action retain the live owner gate.



    offline_workspace_actions = frozenset((



        'list_documents','search_documents','list_holo_notes','list_skills',



        'import_document','propose_skill','test_skill','activate_skill','run_skill',



        'revise_skill','rollback_skill','remove_document','publish_holo_note','unpublish_holo_note',



        'analyze_repository','preview_repository','import_repository','list_repository_analyses','read_repository_analysis',



        'stage_repository_upgrade',



        'list_repair_candidates','list_repairs','test_repair_candidate','activate_repair_candidate','rollback_repair',



        'connectivity_report','saee_registry','workforce_roles','memory_search','memory_remember',



        'saee_autonomy_status','saee_autonomy_configure','saee_autonomy_stop','saee_autonomy_goal','saee_autonomy_cancel_goal','saee_autonomy_cycle',



        'generate_python_tool','repair_python_tool','propose_python_tool','list_python_tools','python_tools_policy','configure_python_tools',



        'test_python_tool','activate_python_tool','run_python_tool','deactivate_python_tool',



        'list_code_skills','generate_code_skill','propose_code_skill','test_code_skill',



        'activate_code_skill','run_code_skill','deactivate_code_skill',



        'rea_workflow_status','rea_workflow_blueprint','rea_workflow_generate',



        'rea_workflow_list','rea_workflow_read','rea_workflow_section','rea_workflow_build','rea_workflow_index',



        'agent_snapshot','instructional_list','improvement_list','list_integrations','mcp_audit',



    )) | CAPABILITY_READ_ONLY_ACTIONS



    request_id = (data.get("request_id") if isinstance(data, dict) else None)



    if not isinstance(request_id, str) or len(request_id)>64:



        request_id = None



    action = data.get("action") if isinstance(data, dict) else None



    people_action = action in (



        'people_list', 'people_save', 'people_delete', 'people_recognition_status',



        'people_recognition_pause', 'people_enroll', 'people_remove_enrollment', 'people_recognize',



    )



    # Do not allow arbitrary localhost clients to enumerate or modify data.



    authorized = bool(



        workspace_client_allowed(sio.get_environ(sid),



            data.get('workspace_token') if isinstance(data, dict) else None,



            os.environ.get('SPARK_WORKSPACE_TOKEN'))



        and audio_loop is not None



        and getattr(audio_loop, "owner_sid", None) == sid



        and getattr(audio_loop, "session", None) is not None



        and (not SETTINGS.get("face_auth_enabled", False)



             or (authenticator and authenticator.authenticated))



    )



    if not authorized and action in offline_workspace_actions:



        authorized=workspace_access_allowed(



            data.get('workspace_token') if isinstance(data,dict) else None,os.environ.get('SPARK_WORKSPACE_TOKEN'),



            face_required=SETTINGS.get('face_auth_enabled',False),



            face_authenticated=bool(authenticator and authenticator.authenticated))



    if people_action:



        authorized = workspace_access_allowed(



            data.get('workspace_token'), os.environ.get('SPARK_WORKSPACE_TOKEN'),



            face_required=SETTINGS.get('face_auth_enabled', False),



            face_authenticated=bool(authenticator and authenticator.authenticated),



        )



    if not authorized:



        await sio.emit("workspace_result", {



            "request_id":request_id,"action":action,"ok":False,



            "message":"Reconnect the Spark desktop workspace. If face lock is enabled, unlock it first."



        },room=sid)



        return



    try:



        project = data.get("project") if isinstance(data, dict) else None



        payload = data.get("payload") if isinstance(data, dict) else None



        if isinstance(action, str) and action in EVOLUTION_ACTIONS:



            phases={'generate_python_tool':'generating','repair_python_tool':'repairing','test_python_tool':'testing','activate_python_tool':'registering','run_python_tool':'running'}



            if action in phases:await sio.emit('generated_tool_progress',{'phase':phases[action],'name':action.replace('_',' '),'project':project},room=sid)



            result = await spark_evolution.execute(action, project, payload)



            if action == 'rea_workflow_speak':



                if getattr(audio_loop, 'provider', None) != 'groq' or not callable(getattr(audio_loop, '_speak_browser', None)):



                    raise MaintenanceError('Connect local Windows speech in Groq mode for quota-free report narration.')



                await audio_loop._speak_browser(result['text'])



                result = {'id': result['id'], 'state': 'narration submitted', 'section': result['section']}



            if action in phases:



                phase='completed' if action=='run_python_tool' else 'registered' if action=='activate_python_tool' else 'generated' if action in ('generate_python_tool','repair_python_tool') else result.get('status','completed')



                await sio.emit('generated_tool_progress',{'phase':phase,'name':result.get('name','Python tool'),'project':project},room=sid)



        elif action in ('pc_task_prepare','pc_task_run','pc_task_history'):
            if action in ('pc_task_prepare', 'pc_task_run'):
                spark_workbench.bridge_switches.require_enabled('autonomy', WorkbenchError)



            spark_workspace.skills._file(project)



            try:result=await pc_tasks.execute(action,project,payload,getattr(audio_loop,'pc_access',None))



            except ValueError as error:raise WorkbenchError(str(error)) from None



        elif isinstance(action, str) and action in WORKBENCH_ACTIONS:



            result = await spark_workbench.execute(action, project, payload)



            if action == 'digest_speak':



                result = await submit_digest_voice(audio_loop, sid, result)



        elif isinstance(action, str) and action in FILE_ORGANIZER_ACTIONS:
            if action in ('organize_apply', 'organize_undo'):
                spark_workbench.bridge_switches.require_enabled('autonomy', FileOrganizerError)



            if action in ('organize_apply', 'organize_undo'):



                access = getattr(audio_loop, 'pc_access', None)



                if not access or not access.enabled():



                    raise FileOrganizerError(



                        'Enable PC autonomy in the active authenticated session to move files.')



            result = await asyncio.to_thread(file_organizer.execute, action, payload)



        elif isinstance(action, str) and action in FILE_INTELLIGENCE_ACTIONS:



            result = await asyncio.to_thread(file_intelligence.execute, action, payload)



        else:
            if action in ('list_holo_notes', 'publish_holo_note'):
                spark_workbench.bridge_switches.require_enabled('holo_files', WorkspaceError)
            if action in ('saee_autonomy_configure', 'saee_autonomy_goal', 'saee_autonomy_cycle'):
                spark_workbench.bridge_switches.require_enabled('autonomy', WorkspaceError)

            result = await asyncio.to_thread(spark_workspace.execute,action,project,payload)



        workspace_project_by_sid[sid] = project



        await sio.emit("workspace_result",{



            "request_id":request_id,"action":action,"ok":True,"result":result



        },room=sid)



    except (WorkspaceError, MaintenanceError, ReaError, SkillError, WorkbenchError, FileOrganizerError, FileIntelligenceError) as error:



        if isinstance(action,str) and action.endswith('_python_tool'):



            await sio.emit('generated_tool_progress',{'phase':'failed','name':'Python tool operation failed','project':data.get('project')},room=sid)



        await sio.emit("workspace_result",{



            "request_id":request_id,"action":action,"ok":False,"message":str(error)[:200]



        },room=sid)



    except Exception:



        # Don't leak local filenames, tokens or SQLite error details to clients.



        await sio.emit("workspace_result",{



            "request_id":request_id,"action":action,"ok":False,



            "message":"Local workspace operation failed. Check document format and disk availability."



        },room=sid)











@sio.event



async def connect(sid, environ):



    print(f"Client connected: {sid}")



    await sio.emit('audio_transport_config', {'mode': AUDIO_TRANSPORT, 'provider': cloud_provider(),



        'groq_vision_available': os.environ.get("SPARK_GROQ_VISION_ENABLED") == "1"}, room=sid)



    await sio.emit('status', {'msg': 'Connected to SPARK Core backend'}, room=sid)



    try:



        if audio_loop and getattr(audio_loop, 'project_manager', None):



            active_project = audio_loop.project_manager.current_project



        else:



            from project_manager import ProjectManager



            active_project = ProjectManager(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).current_project



        await sio.emit('project_update', {'project': active_project}, room=sid)



    except Exception:



        pass



    if cloud_provider() == "groq":



        await sio.emit('ai_status', {



            'state': 'idle', 'model': groq_model(),



            'message': 'Groq is selected. Start hands-free voice to connect.'}, room=sid)



    else:



        await sio.emit('ai_status', live_status(spark.client is not None, spark.MODEL), room=sid)







    global authenticator







    # Callback for Auth Status



    async def on_auth_status(is_auth):



        print(f"[SERVER] Auth status change: {is_auth}")



        await sio.emit('auth_status', {'authenticated': is_auth})







    # Callback for Auth Camera Frames



    async def on_auth_frame(frame_b64):



        await sio.emit('auth_frame', {'image': frame_b64})







    # Initialize Authenticator if not already done



    if authenticator is None:



        authenticator = FaceAuthenticator(



            reference_image_path="reference.jpg",



            on_status_change=on_auth_status,



            on_frame=on_auth_frame



        )







    # Check if already authenticated or needs to start



    if authenticator.authenticated:



        await sio.emit('auth_status', {'authenticated': True})



    else:



        # Check Settings for Auth



        if SETTINGS.get("face_auth_enabled", False):



            await sio.emit('auth_status', {'authenticated': False})



            # Start the auth loop in background



            asyncio.create_task(authenticator.start_authentication_loop())



        else:



            # Bypass Auth



            print("Face Auth Disabled. Auto-authenticating.")



            # We don't change authenticator state to true to avoid confusion if re-enabled?



            # Or we should just tell client it's auth'd.



            await sio.emit('auth_status', {'authenticated': True})







@sio.event



async def get_audio_transport(sid):



    await sio.emit('audio_transport_config', {'mode': AUDIO_TRANSPORT, 'provider': cloud_provider(),



        'groq_vision_available': os.environ.get("SPARK_GROQ_VISION_ENABLED") == "1"}, room=sid)











@sio.event



async def disconnect(sid, reason=None):



    await startup_narrator.cancel(sid)



    global camera_share_sid




    from spark_personal_presenter import controller
    from spark_hermes_autonomy import controller as hermes_jobs
    await hermes_jobs.disconnect(sid)
    await controller.stop(sid)
    await browser_sessions.stop(sid)



    workspace_project_by_sid.pop(sid, None)



    if camera_share_sid == sid:



        camera_share_sid = None



    if audio_loop and getattr(audio_loop, "owner_sid", None) == sid:



        if getattr(audio_loop, "provider", None) == "groq":



            audio_loop.clear_camera_frame()



        for future in groq_pending_approvals.values():



            if not future.done():



                future.set_result(False)



        groq_pending_approvals.clear()



    print(f"Client disconnected: {sid}")



    # AEC playback reference disappears when the Electron owner disconnects.



    # Stop the session rather than switch behind the user's back to a live mic.



    if audio_loop and audio_loop.browser_audio and audio_loop.owner_sid == sid:



        audio_loop.set_paused(True)



        audio_loop.stop()



        if loop_task and not loop_task.done():



            loop_task.cancel()







async def start_groq_audio(sid, data=None):



    """Optional Groq cloud voice, bypassing Gemini Live and ALL local models."""



    global audio_loop, loop_task, live_state, live_message







    if AUDIO_TRANSPORT != "browser_aec":



        await sio.emit('error', {'msg': 'Groq hands-free mode requires browser_aec audio.'}, room=sid)



        return



    if audio_loop and loop_task and not loop_task.done():



        await sio.emit('status', {'msg': 'Groq hands-free session already running.'}, room=sid)



        return



    if not os.environ.get("GROQ_API_KEY"):



        live_state = "setup_required"



        live_message = "Set GROQ_API_KEY in the private backend/.env file."



        await sio.emit('ai_status', {'state': 'setup_required','model': groq_model(),



          'message': 'Groq API key missing. Add GROQ_API_KEY to backend/.env.'}, room=sid)



        return



    # No arbitrary desktop action is authorized by this free-cloud fallback.



    # The fixed-route public APIs provide read-only factual retrieval.



    def on_transcription(payload):



        asyncio.create_task(sio.emit('transcription', payload, room=sid))



    def on_browser_audio(pcm):



        asyncio.create_task(sio.emit('browser_audio', pcm, room=sid))



    def on_browser_tts(payload):



        # Browser's installed Windows voice, not a Groq speech API request.



        asyncio.create_task(sio.emit('browser_tts', payload, room=sid))



    def on_web_sources(payload):



        asyncio.create_task(sio.emit('web_sources', payload, room=sid))



    async def on_workspace_search(query):



        project=workspace_project_by_sid.get(sid, "default")



        try:



            return await asyncio.to_thread(



                spark_workspace.execute,"search_documents",project,{"query":query})



        except (WorkspaceError, OSError):



            return []



    async def on_workspace_action(name, arguments, utterance):



        return await voice_workspace_action(sid, name, arguments, utterance)



    async def on_workbench_command(command):



        if (audio_loop is None or getattr(audio_loop, "owner_sid", None) != sid



                or (SETTINGS.get("face_auth_enabled", False) and not (authenticator and authenticator.authenticated))):



            return "Authenticate to SPARK before using saved preferences, reminders or knowledge lookups."



        project = workspace_project_by_sid.get(sid, "default")



        try:







            if command.get('action', '').startswith('rea_workflow_'):



                return await rea_voice_result(sid, project, command)







            # MCP-backed intents share one authorization and transport path with



            # the Gemini Live tools, so the Groq loop cannot end up carrying a



            # weaker guard than the Gemini one.



            if command.get("action") == "executive_briefing":



                return await executive_voice_briefing(sid)



            intent = MCP_VOICE_INTENTS.get(command.get("action"))



            if intent is not None:



                handler, field, limit = intent



                value = (command.get("payload") or {}).get(field)



                if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:



                    return "That request needs a " + field + " of at most " + str(limit) + " characters."



                return await handler(sid, value.strip())



            # Voice governance: only the parsed read-only capability surface



            # and the legacy preference/reminder intents may execute; every



            # mutating capability action needs the owner in the Capabilities



            # Center. (Speech transcription never grants execution authority.)



            if command.get("action") not in VOICE_WORKBENCH_ACTIONS:



                return ("That action is not governed for voice; open the "



                        "Capabilities Center in SPARK to run it as the owner.")



            result = await spark_workbench.execute(command["action"], project, command["payload"])



            if command['action']=='agent_snapshot':



                counts={}



                for job in result['jobs']:



                    counts[job['state']]=counts.get(job['state'],0)+1



                return ('Agent workloads: '+', '.join(str(count)+' '+state.replace('_',' ') for state,count in counts.items())) if counts else 'No agent workloads in this project.'



            if command['action']=='intelligence_health':



                return 'Spark core is '+result['state']+'. '+str(result['interrupted_jobs'])+' interrupted workloads need review.'



            if command["action"] == "save_preference":



                return "Saved locally: "+result["key"]+" is "+result["value"]



            if command["action"] == "add_agenda":



                return "Reminder saved. SPARK will show it when due while this project is connected."



            # Governed capability results are spoken back in an honest,



            # bounded summary; unknown shapes stay readable but never hidden.



            if command["action"] == "opencode_select":



                return capability_voice_summary(command["action"], result)



            if command["action"] in CAPABILITY_VOICE_ACTIONS:



                spoken = capability_voice_summary(command["action"], result)



                return (spoken[:600] if spoken else



                        "Capability action completed; open the Capabilities "



                        "Center in SPARK for the full result.")



            preferences = result["preference"]



            return ("; ".join(p["key"]+": "+p["value"] for p in preferences)[:600]



                    or "No preferences saved in this project.")



        except (WorkbenchError, SkillError, OSError) as error:



            if command.get("action") == "opencode_select" or command.get("action") in CAPABILITY_VOICE_ACTIONS:



                # Honest answer surface: scoped refusals are owner-facing by design.



                return str(error)[:400]



            return "The local workbench action could not complete."



    async def on_desktop_approval(payload):



        # Speech transcription does not grant execution authority.



        import uuid



        request_id = str(uuid.uuid4())



        future = asyncio.get_running_loop().create_future()



        groq_pending_approvals[request_id] = future



        try:



            await sio.emit("tool_confirmation_request", {



                "id":request_id,"tool":payload["tool"],"args":payload["args"]



            },room=sid)



            return bool(await asyncio.wait_for(future,timeout=30))



        except asyncio.TimeoutError:



            return False



        finally:



            groq_pending_approvals.pop(request_id,None)



    def on_error(message):



        asyncio.create_task(sio.emit('error', {'msg': str(message)[:180]}, room=sid))



    def on_live_status(payload):



        global live_state, live_message



        live_state = payload.get('state', 'error')



        live_message = payload.get('message', '')



        asyncio.create_task(sio.emit('ai_status', payload, room=sid))



    try:



        audio_loop=GroqVoiceLoop(



            on_transcription=on_transcription,



            on_browser_audio=on_browser_audio,



            on_browser_tts=on_browser_tts,



            on_web_sources=on_web_sources,



            on_desktop_approval=on_desktop_approval,



            on_workspace_search=on_workspace_search,



            on_workbench_command=on_workbench_command,



            on_workspace_action=on_workspace_action,



            on_error=on_error,



            on_live_status=on_live_status,



        )



        audio_loop.owner_sid=sid



        audio_loop.pc_access=session_pc_access(sid, data)



        audio_loop.jarvis_access=session_jarvis_access(sid, data)



        audio_loop.generated_tools=session_generated_tools(sid)



        # Seed cloud voice with the persisted conversation so it resumes with



        # continuity. The Gemini path primes its own Live session separately.



        try:



            from project_manager import ProjectManager



            _pm = ProjectManager(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))



            audio_loop.project_manager = _pm



            audio_loop.restore_conversation()



        except Exception:



            pass



        audio_loop.set_paused(True)



        live_state='connecting'



        live_message='Starting Groq cloud hands-free speech.'



        loop_task=asyncio.create_task(audio_loop.run())



        def on_exit(task):



            global audio_loop, loop_task, live_state



            if task is loop_task:



                loop_task=None



                audio_loop=None



                live_state='idle'



        loop_task.add_done_callback(on_exit)



    except GroqUnavailable as exc:



        live_state='setup_required'



        await sio.emit('ai_status', {



            'state':'setup_required','model':groq_model(),



            'message':str(exc)}, room=sid)



    except Exception:



        live_state='error'



        await sio.emit('ai_status', {



            'state':'error','model':groq_model(),



            'message':'Groq voice engine failed to initialize.'}, room=sid)











@sio.event



async def start_audio(sid, data=None):



    global audio_loop, loop_task, live_state, live_message, camera_share_sid



    # Reconfirmation is required for every new voice session.



    camera_share_sid = None



    for future in groq_pending_approvals.values():



        if not future.done():



            future.set_result(False)



    groq_pending_approvals.clear()







    # Optional: Block if not authenticated



    # Only block if auth is ENABLED and not authenticated



    if SETTINGS.get("face_auth_enabled", False):



        if authenticator and not authenticator.authenticated:



            print("Blocked start_audio: Not authenticated.")



            await sio.emit('error', {'msg': 'Authentication Required'})



            return







    await startup_narrator.cancel(sid)



    if startup_narrator.job and not startup_narrator.job.done():



        await sio.emit('error', {'msg': 'Another Spark window is delivering a startup briefing.'}, room=sid)



        return



    if cloud_provider() == "groq":



        await start_groq_audio(sid, data)



        return







    if spark.client is None:



        live_state = "setup_required"



        live_message = "Configure the SPARK Gemini key."



        await sio.emit('ai_status', live_status(False, spark.MODEL), room=sid)



        return







    request_transport = data.get("transport") if isinstance(data, dict) else None



    if request_transport and request_transport != AUDIO_TRANSPORT:



        await sio.emit('error', {'msg': 'Audio transport mismatch; restart SPARK with the selected launcher mode.'}, room=sid)



        return



    print("Starting SPARK Live Audio Loop...")







    device_index = None



    device_name = None



    if data:



        if 'device_index' in data:



            device_index = data['device_index']



        if 'device_name' in data:



            device_name = data['device_name']







    print(f"Using input device: Name='{device_name}', Index={device_index}")







    if audio_loop:



        if loop_task and (loop_task.done() or loop_task.cancelled()):



             print("Audio loop task appeared finished/cancelled. Clearing and restarting...")



             audio_loop = None



             loop_task = None



        else:



             print("Audio loop already running. Re-connecting client to session.")



             await sio.emit('status', {'msg': 'SPARK Already Running'})



             return











    # Emit a compact visualization level at most ten times a second.



    # Never serialize the full PCM chunk into thousands of JSON integers.



    audio_meter = AudioMeter()



    def on_audio_data(data_bytes):



        level = audio_meter.sample(data_bytes)



        if level is not None:



            asyncio.create_task(sio.emit('audio_level', {'value': level}))







    def on_browser_audio(data_bytes):



        # Socket.IO emits raw binary; never JSON-serialize speaker PCM.



        asyncio.create_task(sio.emit('browser_audio', data_bytes, room=sid))







    # Google Search attribution is source metadata, never generated HTML.



    # Only the session owner receives these clickable citations.



    def on_web_sources(payload):



        asyncio.create_task(sio.emit('web_sources', payload, room=sid))







    # Callback to send CAL data to frontend



    def on_cad_data(data):



        info = f"{len(data.get('vertices', []))} vertices" if 'vertices' in data else f"{len(data.get('data', ''))} bytes (STL)"



        print(f"Sending CAD data to frontend: {info}")



        asyncio.create_task(sio.emit('cad_data', data))







    # Callback to send Browser data to frontend



    def on_web_data(data):



        print(f"Sending Browser data to frontend: {len(data.get('log', ''))} chars logs")



        asyncio.create_task(sio.emit('browser_frame', data))











    # The four MCP-backed Live tools all delegate to the module-level handlers,



    # which carry the session guard and are shared with the Groq voice path.



    async def on_graphify_query(question):



        return await graphify_voice_query(sid, question)







    async def on_graphiti_query(question):



        return await graphiti_voice_query(sid, question)







    async def on_graphiti_entity(entity):



        return await graphiti_entity_history(sid, entity)







    async def on_hermes_query(kind):



        return await hermes_experience(sid, kind)







    async def on_obsidian_read(path):
        return await obsidian_read(sid, path)

    async def on_obsidian_search(query):



        return await obsidian_search(sid, query)







    async def on_executive_briefing():



        return await executive_voice_briefing(sid)







    async def on_workspace_action(name, arguments, utterance):



        return await voice_workspace_action(sid, name, arguments, utterance)







    # Callback to send Transcription data to frontend



    def on_transcription(data):



        # data = {"sender": "User"|"SPARK", "text": "..."}



        asyncio.create_task(sio.emit('transcription', data))







    # Callback to send Confirmation Request to frontend



    def on_tool_confirmation(data):



        # data = {"id": "uuid", "tool": "tool_name", "args": {...}}



        print(f"Requesting confirmation for tool: {data.get('tool')}")



        # Only the initiating SPARK window may approve a desktop launch.



        asyncio.create_task(sio.emit('tool_confirmation_request', data, room=sid))







    # Callback to send CAD status to frontend



    def on_cad_status(status):



        # status can be:



        # - a string like "generating" (from spark.py handle_cad_request)



        # - a dict with {status, attempt, max_attempts, error} (from CadAgent)



        if isinstance(status, dict):



            print(f"Sending CAD Status: {status.get('status')} (attempt {status.get('attempt')}/{status.get('max_attempts')})")



            asyncio.create_task(sio.emit('cad_status', status))



        else:



            # Legacy: simple string



            print(f"Sending CAD Status: {status}")



            asyncio.create_task(sio.emit('cad_status', {'status': status}))







    # Callback to send CAD thoughts to frontend (streaming)



    def on_cad_thought(thought_text):



        asyncio.create_task(sio.emit('cad_thought', {'text': thought_text}))







    # Callback to send Project Update to frontend



    def on_project_update(project_name):



        print(f"Sending Project Update: {project_name}")



        asyncio.create_task(sio.emit('project_update', {'project': project_name}))







    # Callback to send Device Update to frontend



    def on_device_update(devices):



        # devices is a list of dicts



        print(f"Sending Kasa Device Update: {len(devices)} devices")



        asyncio.create_task(sio.emit('kasa_devices', devices))







    # Callback to send Error to frontend



    def on_error(msg):



        print(f"Sending Error to frontend: {msg}")



        asyncio.create_task(sio.emit('error', {'msg': msg}))







    # Cinematic one-turn microphone lock is reflected in the real UI state.



    # The backend alone is authoritative for when a user may rearm.



    def on_mic_safety(payload):



        asyncio.create_task(sio.emit('mic_safety', payload))







    # Initialize SPARK Live. A running socket is not proof of provider connection.



    session_loop = None



    def on_live_status(payload):



        global live_state, live_message



        if audio_loop is not session_loop:



            return



        live_state = payload.get("state", "error")



        live_message = payload.get("message", "")



        asyncio.create_task(sio.emit('ai_status', payload, room=sid))







    try:



        print(f"Initializing AudioLoop with device_index={device_index}")



        audio_loop = spark.AudioLoop(



            video_mode="none",



            on_audio_data=on_audio_data,



            on_browser_audio=on_browser_audio if AUDIO_TRANSPORT == "browser_aec" else None,



            on_web_sources=on_web_sources,



            on_graphify_query=on_graphify_query,



            on_graphiti_query=on_graphiti_query,



            on_graphiti_entity=on_graphiti_entity,



            on_hermes_query=on_hermes_query,



            on_obsidian_search=on_obsidian_search,
            on_obsidian_read=on_obsidian_read,



            on_executive_briefing=on_executive_briefing,



            on_workspace_action=on_workspace_action,



            browser_audio=AUDIO_TRANSPORT == "browser_aec",



            on_cad_data=on_cad_data,



            on_web_data=on_web_data,



            on_transcription=on_transcription,



            on_tool_confirmation=on_tool_confirmation,



            on_cad_status=on_cad_status,



            on_cad_thought=on_cad_thought,



            on_project_update=on_project_update,



            on_device_update=on_device_update,



            on_error=on_error,



            on_live_status=on_live_status,



            on_mic_safety=on_mic_safety,







            input_device_index=device_index,



            input_device_name=device_name,



            kasa_agent=kasa_agent



        )



        print("AudioLoop initialized successfully.")



        session_loop = audio_loop







        audio_loop.owner_sid = sid  # Approval ownership even in native fallback.



        audio_loop.trace_session = str(sid)[:20]  # Redacted tool-trace correlation.



        audio_loop.pc_access = session_pc_access(sid, data)



        audio_loop.jarvis_access = session_jarvis_access(sid, data)



        audio_loop.generated_tools = session_generated_tools(sid)



        audio_loop.browser_ready = False







        # Apply current permissions



        audio_loop.update_permissions(SETTINGS["tool_permissions"])







        # Browser mode cannot transmit until the renderer verifies actual AEC.



        if AUDIO_TRANSPORT == "browser_aec":



            audio_loop.set_paused(True)







        # Check initial mute state



        if data and data.get('muted', False):



            print("Starting with Audio Paused")



            audio_loop.set_paused(True)







        live_state = "connecting"



        live_message = "Connecting to Gemini Live..."



        await sio.emit('ai_status', {



            'state': 'connecting', 'model': spark.MODEL,



            'message': 'Opening SPARK Gemini Live session...'})



        print("Creating asyncio task for AudioLoop.run()")



        loop_task = asyncio.create_task(audio_loop.run())







        # Add a done callback to catch silent failures in the loop



        def handle_loop_exit(task):



            global live_state, live_message, audio_loop, loop_task



            if task is not loop_task:



                return



            try:



                task.result()



            except asyncio.CancelledError:



                print("Audio Loop Cancelled")



            except Exception as e:



                print("SPARK Live session terminated; see backend log for details.")



                live_state = "error"



                live_message = "Gemini Live connection or audio session failed."



                asyncio.create_task(sio.emit('ai_status', {



                    'state': 'error', 'model': spark.MODEL,



                    'message': 'SPARK Live audio loop stopped unexpectedly.'}))



            finally:



                if loop_task is task:



                    loop_task = None



                    audio_loop = None







        loop_task.add_done_callback(handle_loop_exit)







        # Load saved printers



        saved_printers = SETTINGS.get("printers", [])



        if saved_printers and audio_loop.printer_agent:



            print(f"[SERVER] Loading {len(saved_printers)} saved printers...")



            for p in saved_printers:



                audio_loop.printer_agent.add_printer_manually(



                    name=p.get("name", p["host"]),



                    host=p["host"],



                    port=p.get("port", 80),



                    printer_type=p.get("type", "moonraker"),



                    camera_url=p.get("camera_url")



                )







        # Start Printer Monitor



        asyncio.create_task(monitor_printers_loop())







    except Exception as e:



        print(f"CRITICAL ERROR STARTING SPARK: {e}")



        import traceback



        traceback.print_exc()



        live_state = "error"



        live_message = "Gemini Live connection or audio session failed."



        await sio.emit('ai_status', {



            'state': 'error', 'model': spark.MODEL,



            'message': 'SPARK Core could not start its audio engine. Check the backend terminal.'})



        audio_loop = None # Ensure we can try again











async def monitor_printers_loop():



    """Background task to query printer status periodically."""



    print("[SERVER] Starting Printer Monitor Loop")



    while audio_loop and audio_loop.printer_agent:



        try:



            agent = audio_loop.printer_agent



            if not agent.printers:



                await asyncio.sleep(5)



                continue







            tasks = []



            for host, printer in agent.printers.items():



                if printer.printer_type.value != "unknown":



                    tasks.append(agent.get_print_status(host))







            if tasks:



                results = await asyncio.gather(*tasks, return_exceptions=True)



                for res in results:



                    if isinstance(res, Exception):



                        pass # Ignore errors for now



                    elif res:



                        # res is PrintStatus object



                        await sio.emit('print_status_update', res.to_dict())







        except asyncio.CancelledError:



            print("[SERVER] Printer Monitor Cancelled")



            break



        except Exception as e:



            print(f"[SERVER] Monitor Loop Error: {e}")







        await asyncio.sleep(2) # Update every 2 seconds for responsiveness







@sio.event



async def stop_audio(sid):



    global audio_loop, loop_task, live_state, camera_share_sid



    if audio_loop and getattr(audio_loop, "owner_sid", None) != sid:



        return



    camera_share_sid = None



    if audio_loop and getattr(audio_loop,"provider",None)=="groq":



        audio_loop.clear_camera_frame()



    for future in groq_pending_approvals.values():



        if not future.done():



            future.set_result(False)



    groq_pending_approvals.clear()



    if audio_loop:



        audio_loop.stop()



        if loop_task and not loop_task.done():



            loop_task.cancel()  # Cancel old Live socket and all native/browser audio tasks.



        print("Stopping Audio Loop")



        audio_loop = None



        live_state = 'idle'



        await sio.emit('ai_status', live_status(spark.client is not None, spark.MODEL))



        await sio.emit('status', {'msg': 'SPARK Stopped'})







@sio.event



async def browser_audio_ready(sid, data=None):



    # Media access can fail. Keep mic CLOSED until Chromium reports



    # an active echo-cancelled capture + playback graph.



    if (AUDIO_TRANSPORT != "browser_aec" or not audio_loop



            or not audio_loop.browser_audio or audio_loop.owner_sid != sid



            or not audio_loop.session):



        return



    audio_loop.browser_ready = True



    audio_loop.set_paused(bool(data.get("muted", False)) if isinstance(data, dict) else True)



    await sio.emit('audio_transport_status',



        {'ready': True, 'mode': 'browser_aec', 'muted': audio_loop.paused}, room=sid)



    if getattr(audio_loop,"provider",None)=="groq":



        # Start only after AEC and speaker readiness, not merely after a



        # websocket connects. Groq text/Whisper are never used for greeting.



        asyncio.create_task(audio_loop.start_greeting())











@sio.event



async def browser_speech_done(sid, data=None):



    # Only the owning cockpit may release the microphone after local TTS.



    if (not audio_loop or getattr(audio_loop,"provider",None)!="groq"



            or audio_loop.owner_sid != sid or not audio_loop.browser_ready):



        return



    audio_loop.browser_speech_done(error=bool(data.get("error",False))



                                  if isinstance(data,dict) else True)











@sio.event



async def browser_audio_error(sid, data=None):



    if audio_loop and audio_loop.browser_audio and audio_loop.owner_sid == sid:



        audio_loop.set_paused(True)



        audio_loop.browser_ready = False



        await sio.emit('audio_transport_status',



            {'ready': False, 'mode': 'browser_aec',



             'message': 'Windows microphone AEC or Chromium speaker is unavailable.'}, room=sid)











@sio.event



async def browser_mic_pcm(sid, payload):



    if (AUDIO_TRANSPORT != "browser_aec" or not audio_loop or



            not audio_loop.browser_audio or audio_loop.owner_sid != sid



            or not audio_loop.session or audio_loop.paused or



            not getattr(audio_loop, "accepting_mic", True) or



            not audio_loop.browser_ready or audio_loop.out_queue is None):



        return



    try:



        pcm = validate_pcm(payload)



        audio_loop.out_queue.put_nowait({'data': pcm, 'mime_type': 'audio/pcm'})



    except (ValueError, asyncio.QueueFull):



        # No oversized, malformed or excessive audio may enter Gemini.



        return











@sio.event



async def pause_audio(sid):



    global audio_loop



    if audio_loop:



        audio_loop.set_paused(True)



        print("Pausing Audio")



        await sio.emit('mic_safety', {'muted': True, 'reason': 'user_muted'})



        await sio.emit('status', {'msg': 'Audio Paused'})







@sio.event



async def resume_audio(sid):



    global audio_loop



    if audio_loop and audio_loop.session:



        if audio_loop.browser_audio:



            # A button may NEVER turn on raw PCM before Chrome verifies AEC.



            if not getattr(audio_loop, "browser_ready", False):



                await sio.emit('audio_transport_status',



                    {'ready': False, 'mode': 'browser_aec',



                     'message': 'Echo cancellation is not ready; microphone remains blocked.'},



                    room=sid)



                return



            audio_loop.set_paused(False)



            await sio.emit('mic_safety', {'muted': False, 'reason': 'aec_enabled'}, room=sid)



            return



        # Never let a click re-enable mic while speaker playback or the



        # acoustic cooldown is still active. Cinematic mode also requires



        # a fresh user gesture after every assistant reply.



        if not audio_loop.echo_gate.rearm():



            await sio.emit('mic_safety', {



                'muted': True, 'reason': 'wait_for_speaker',



                'message': 'SPARK is still speaking. Activate the microphone after the response.'



            }, room=sid)



            return



        audio_loop.set_paused(False)



        print("Resuming Audio")



        await sio.emit('mic_safety', {'muted': False, 'reason': 'user_rearmed'}, room=sid)



        await sio.emit('status', {'msg': 'SPARK microphone resumed'}, room=sid)



    else:



        await sio.emit('ai_status', {



            'state': live_state if live_state in ('error', 'setup_required') else 'disconnected',



            'model': spark.MODEL,



            'message': 'SPARK Live is not connected. Check Gemini key, model and microphone.'}, room=sid)







@sio.event



async def confirm_tool(sid, data):



    # Fail closed: tool approvals belong solely to the initiating cockpit,



    # never any other Socket.IO client on the local port.



    if (not audio_loop or getattr(audio_loop, "owner_sid", None) != sid



            or not isinstance(data, dict)



            or not isinstance(data.get('id'), str)



            or type(data.get('confirmed')) is not bool):



        return



    request_id = data['id']



    confirmed = data['confirmed']







    print(f"[SERVER DEBUG] Received confirmation response for {request_id}: {confirmed}")







    if getattr(audio_loop,"provider",None) == "groq":



        future=groq_pending_approvals.get(request_id)



        if future and not future.done():



            future.set_result(confirmed)



    elif audio_loop:



        audio_loop.resolve_tool_confirmation(request_id, confirmed)







@sio.event



async def shutdown(sid, data=None):



    """Gracefully shutdown the server when the application closes."""



    global audio_loop, loop_task, authenticator



    await browser_sessions.close()







    print("[SERVER] ========================================")



    print("[SERVER] SHUTDOWN SIGNAL RECEIVED FROM FRONTEND")



    print("[SERVER] ========================================")







    # Stop audio loop



    if audio_loop:



        print("[SERVER] Stopping Audio Loop...")



        audio_loop.stop()



        audio_loop = None







    # Cancel the loop task if running



    if loop_task and not loop_task.done():



        print("[SERVER] Cancelling loop task...")



        loop_task.cancel()



        loop_task = None







    # Stop authenticator if running



    if authenticator:



        print("[SERVER] Stopping Authenticator...")



        authenticator.stop()







    print("[SERVER] Graceful shutdown complete. Terminating process...")







    # Force exit immediately - os._exit bypasses cleanup but ensures termination



    os._exit(0)







@sio.event



async def user_input(sid, data):



    if (not isinstance(data, dict) or not audio_loop



            or getattr(audio_loop, 'owner_sid', None) != sid



            or (SETTINGS.get('face_auth_enabled', False)



                and not (authenticator and authenticator.authenticated))):



        return



    text = data.get('text')

    from spark_cli_execution import recognize as local_cli_match

    if local_cli_match(text):
        if not sio.manager.is_connected(sid, "/"):
            return

        reply = await voice_workspace_action(
            sid, "local_cli_voice", {}, text
        )

        answer = (
            reply.get("text")
            or reply.get("error")
            or "Local execution returned no verified result."
        )

        await sio.emit(
            "transcription",
            {"sender": "Spark", "text": answer},
            room=sid
        )

        print("[CA08C5] LOCAL_CLI_TYPED_RESULT", flush=True)
        return




    print(f"[SPARK] Received typed input ({len(text or '')} characters)")



    from spark_tool_trace import record as tool_trace_record



    if text and getattr(audio_loop, "provider", None) == "groq":



        tool_trace_record("typed_input", route="groq_engine", session=str(sid)[:20],



                          outcome="text_engine_no_provider_tools",



                          detail=f"text_chars={len(text)}")



    elif text:



        tool_trace_record("typed_input", route="gemini_live", session=str(sid)[:20],



                          outcome="routed_to_live_session",



                          detail=f"text_chars={len(text)}")



    else:



        tool_trace_record("typed_input", route="gemini_live", session=str(sid)[:20],



                          outcome="empty_text")







    if not audio_loop:



        await sio.emit('error', {'msg': 'SPARK Core unavailable. Configure Gemini and reconnect.'}, room=sid)



        return







    if not audio_loop.session:



        await sio.emit('error', {'msg': 'Selected AI provider is not ready.'}, room=sid)



        return












    from spark_learning_intelligence import (

        recognize as learning_match,

        learning_report

    )



    if learning_match(text):

        if not sio.manager.is_connected(sid, "/"):

            return



        report = await asyncio.to_thread(learning_report)



        try:

            hermes_status = await asyncio.wait_for(

                hermes_experience(sid, "status"),

                timeout=45

            )

        except Exception:

            hermes_status = "Hermes status unavailable."



        await sio.emit(

            "transcription",

            {

                "sender": "Spark",

                "text": report + " Hermes: " + str(hermes_status)

            },

            room=sid

        )



        print("[QA6] COGNITIVE_REPORT_RETURNED", flush=True)

        return



    from spark_adaptive_voice import recognize as adaptive_match





    if adaptive_match(text):


        if not sio.manager.is_connected(sid, "/"):


            return





        print("[QA5] LOCAL_COMMAND_INTERCEPTED", flush=True)





        from spark_adaptive_voice import run_qualification





        result = await asyncio.to_thread(run_qualification)





        await sio.emit(


            "transcription",


            {"sender": "Spark", "text": result},


            room=sid


        )





        print("[QA5] LOCAL_RESULT_RETURNED", flush=True)


        return





    if text and getattr(audio_loop, "provider", None) == "groq":



        if getattr(audio_loop,"owner_sid",None) != sid:



            return



        if SETTINGS.get("face_auth_enabled", False) and (



            not authenticator or not authenticator.authenticated



        ):



            return



        asyncio.create_task(audio_loop.handle_text(text))



        return







    if text:



        from spark_workbench_voice import parse_workbench_command



        command = parse_workbench_command(text)







        from spark_engineering_commands import recognize, handle_command







        engineering_action = recognize(text)







        if (engineering_action is not None and not (command and command.get('action') == 'learning_status')):



            if (



                audio_loop is None



                or getattr(audio_loop, "owner_sid", None) != sid



                or getattr(audio_loop, "session", None) is None



                or not sio.manager.is_connected(sid, "/")



                or (



                    SETTINGS.get("face_auth_enabled", False)



                    and not (



                        authenticator and authenticator.authenticated



                    )



                )



            ):



                engineering_reply = (



                    "DENIED: Active authorized SPARK session required."



                )



            else:



                try:



                    engineering_reply = await asyncio.to_thread(



                        handle_command, sid, engineering_action



                    )



                except Exception:



                    engineering_reply = (



                        "HOLD: Engineering command failed."



                    )







            await sio.emit(



                "transcription",



                {"sender": "Spark", "text": engineering_reply},



                room=sid



            )



            return







        if command and command.get('action') in {'opencode_select', 'opencode_status', 'learning_status'}:



            reply = await voice_workspace_action(sid, 'opencode_voice_command', {}, text)



            await sio.emit('transcription', {'sender': 'Spark', 'text': reply.get('text') or reply.get('error')}, room=sid)



            return



        if command and command.get('action') == 'digest_speech':



            try:



                project = workspace_project_by_sid.get(sid, 'default')



                payload = await spark_workbench.execute('digest_speech', project, {'digest': ''})



                await submit_digest_voice(audio_loop, sid, payload)



            except WorkbenchError as error:



                await sio.emit('error', {'msg': str(error)}, room=sid)



            return



        print("[SPARK] Sending typed turn to Gemini Live")



        memory = ""



        if audio_loop.project_manager:



            memory = await asyncio.to_thread(audio_loop.project_manager.format_memory_context, text)



        



        # Log User Input to Project History



        if audio_loop and audio_loop.project_manager:



            audio_loop.project_manager.log_chat("User", text)



            



        # Use the currently documented Live SDK client-content interface for



        # finished typed turns; realtime media is a separate input stream.



        try:



            if camera_share_sid == sid and audio_loop._latest_image_payload:



                frame = audio_loop._latest_image_payload["data"]



                if isinstance(frame, str):



                    import base64



                    frame = base64.b64decode(frame)



                await audio_loop.session.send_realtime_input(



                    video=spark.types.Blob(data=frame, mime_type="image/jpeg"))



            await audio_loop.session.send_client_content(



                turns={"role": "user", "parts": [{"text": memory}, {"text": text}] if memory else [{"text": text}]}, turn_complete=True)



            tool_trace_record("typed_turn_sent", route="gemini_live",



                              session=str(sid)[:20], outcome="ok")



        except Exception:



            await sio.emit('error', {



                'msg': 'Could not send text to Gemini Live. The session may have closed.'}, room=sid)







import json



from datetime import datetime



from pathlib import Path







# ... (imports)







@sio.event



async def set_camera_sharing(sid, data):



    """Only the active Gemini session owner can explicitly enable camera sharing."""



    global camera_share_sid, camera_frame_last_at



    requested = data.get("enabled") if isinstance(data, dict) else None



    is_owner = bool(



        audio_loop and getattr(audio_loop, "owner_sid", None) == sid



    )



    if is_owner and type(requested) is bool:



        if not requested:



            camera_share_sid = None



            camera_frame_last_at = 0.0



            if getattr(audio_loop,"provider",None) == "groq":



                audio_loop.clear_camera_frame()



            elif audio_loop is not None:



                # Do not reuse a Gemini JPEG on a later typed question after revoke.



                audio_loop._latest_image_payload = None



        elif (



            cloud_provider() == "gemini"



            and getattr(audio_loop, "session", None)



            and callable(getattr(audio_loop, "send_frame", None))



            and live_state == "connected"



            and (



                not SETTINGS.get("face_auth_enabled", False)



                or (authenticator and authenticator.authenticated)



            )



        ):



            camera_share_sid = sid



            camera_frame_last_at = 0.0



        elif (



            cloud_provider() == "groq"



            and os.environ.get("SPARK_GROQ_VISION_ENABLED") == "1"



            and isinstance(audio_loop, GroqVoiceLoop)



            and getattr(audio_loop, "session", None)



            and live_state == "connected"



            and (



                not SETTINGS.get("face_auth_enabled", False)



                or (authenticator and authenticator.authenticated)



            )



        ):



            camera_share_sid = sid



            camera_frame_last_at = 0.0



    await sio.emit(



        "camera_sharing_status",



        {"enabled": bool(is_owner and camera_share_sid == sid)},



        room=sid,



    )











@sio.event



async def video_frame(sid, data):



    """Cache Groq preview locally, or forward opt-in Gemini video to Live."""



    global camera_frame_last_at



    if cloud_provider() == "groq":



        if not can_groq_vision_frame(



            provider=cloud_provider(),



            owner_sid=getattr(audio_loop,"owner_sid",None),



            sender_sid=sid,



            sharing_sid=camera_share_sid,



            session_ready=bool(



                isinstance(audio_loop, GroqVoiceLoop)



                and audio_loop.session and live_state == "connected"



                and os.environ.get("SPARK_GROQ_VISION_ENABLED") == "1"



            ),



            authenticated=bool(



                not SETTINGS.get("face_auth_enabled",False)



                or (authenticator and authenticator.authenticated)



            ),



        ):



            return



        now=time.monotonic()



        if now-camera_frame_last_at < 0.9:



            return



        from spark_camera_frames import validate_camera_frame



        try:



            frame=validate_camera_frame(data.get("image") if isinstance(data,dict) else None)



        except ValueError:



            await sio.emit('error', {'msg':'Rejected invalid or oversized camera frame.'},room=sid)



            return



        camera_frame_last_at=now



        audio_loop.set_camera_frame(frame)



        return



    if not can_stream_camera(



        provider=cloud_provider(),



        owner_sid=getattr(audio_loop, "owner_sid", None),



        sender_sid=sid,



        sharing_sid=camera_share_sid,



        session_ready=bool(



            audio_loop and getattr(audio_loop, "session", None)



            and callable(getattr(audio_loop, "send_frame", None))



            and live_state == "connected"



        ),



        authenticated=bool(



            not SETTINGS.get("face_auth_enabled", False)



            or (authenticator and authenticator.authenticated)



        ),



    ):



        return



    now = time.monotonic()



    if now - camera_frame_last_at < 0.9:



        return



    from spark_camera_frames import validate_camera_frame



    try:



        frame = validate_camera_frame(data.get("image") if isinstance(data, dict) else None)



    except ValueError:



        await sio.emit('error', {'msg': 'Rejected invalid or oversized camera frame.'}, room=sid)



        return



    camera_frame_last_at = now



    await audio_loop.send_frame(frame)







@sio.event



async def save_memory(sid, data):



    try:



        messages = data.get('messages', [])



        if not messages:



            print("No messages to save.")



            return







        # Ensure directory exists



        memory_dir = Path("long_term_memory")



        memory_dir.mkdir(exist_ok=True)







        # Generate filename



        # Use provided filename if available, else timestamp



        provided_name = data.get('filename')



        



        if provided_name:



            # Simple sanitization



            if not provided_name.endswith('.txt'):



                provided_name += '.txt'



            # Prevent directory traversal



            filename = memory_dir / Path(provided_name).name 



        else:



            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")



            filename = memory_dir / f"memory_{timestamp}.txt"







        # Write to file



        with open(filename, 'w', encoding='utf-8') as f:



            for msg in messages:



                sender = msg.get('sender', 'Unknown')



                text = msg.get('text', '')



        print(f"Conversation saved to {filename}")



        await sio.emit('status', {'msg': 'Memory Saved Successfully'})







    except Exception as e:



        print(f"Error saving memory: {e}")



        await sio.emit('error', {'msg': f"Failed to save memory: {str(e)}"})







@sio.event



async def upload_memory(sid, data):



    if (not audio_loop or getattr(audio_loop, 'owner_sid', None) != sid



            or (SETTINGS.get('face_auth_enabled', False)



                and not (authenticator and authenticator.authenticated))):



        return



    print(f"Received memory upload request")



    try:



        memory_text = data.get('memory', '')



        if not memory_text:



            print("No memory data provided.")



            return







        if not audio_loop:



             print("[SERVER DEBUG] [Error] Audio loop is None. Cannot load memory.")



             await sio.emit('error', {'msg': "System not ready (Audio Loop inactive)"})



             return



        



        if not audio_loop.session:



             print("[SERVER DEBUG] [Error] Session is None. Cannot load memory.")



             await sio.emit('error', {'msg': "System not ready (No active session)"})



             return







        # Send to model



        print("Sending memory context to model...")



        context_msg = f"System Notification: The user has uploaded a long-term memory file. Please load the following context into your understanding. The format is a text log of previous conversations:\n\n{memory_text}"



        



        await audio_loop.session.send(input=context_msg, end_of_turn=True)



        print("Memory context sent successfully.")



        await sio.emit('status', {'msg': 'Memory Loaded into Context'})







    except Exception as e:



        print(f"Error uploading memory: {e}")



        await sio.emit('error', {'msg': f"Failed to upload memory: {str(e)}"})







@sio.event



async def discover_kasa(sid):



    print(f"Received discover_kasa request")



    try:



        devices = await kasa_agent.discover_devices()



        await sio.emit('kasa_devices', devices)



        await sio.emit('status', {'msg': f"Found {len(devices)} Kasa devices"})



        



        # Save to settings



        # devices is a list of full device info dicts. minimizing for storage.



        saved_devices = []



        for d in devices:



            saved_devices.append({



                "ip": d["ip"],



                "alias": d["alias"],



                "model": d["model"]



            })



        



        # Merge with existing to preserve any manual overrides? 



        # For now, just overwrite with latest scan result + previously known if we want to be fancy,



        # but user asked for "Any new devices that are scanned are added there".



        # A simple full persistence of current state is safest.



        SETTINGS["kasa_devices"] = saved_devices



        save_settings()



        print(f"[SERVER] Saved {len(saved_devices)} Kasa devices to settings.")



        



    except Exception as e:



        print(f"Error discovering kasa: {e}")



        await sio.emit('error', {'msg': f"Kasa Discovery Failed: {str(e)}"})







@sio.event



async def iterate_cad(sid, data):



    # data: { prompt: "make it bigger" }



    prompt = data.get('prompt')



    print(f"Received iterate_cad request: '{prompt}'")



    



    if not audio_loop or not audio_loop.cad_agent:



        await sio.emit('error', {'msg': "CAD Agent not available"})



        return







    try:



        # Notify user work has started



        await sio.emit('status', {'msg': 'Iterating design...'})



        await sio.emit('cad_status', {'status': 'generating'})



        



        # Call the agent with project path



        cad_output_dir = str(audio_loop.project_manager.get_current_project_path() / "cad")



        result = await audio_loop.cad_agent.iterate_prototype(prompt, output_dir=cad_output_dir)



        



        if result:



            info = f"{len(result.get('data', ''))} bytes (STL)"



            print(f"Sending updated CAD data: {info}")



            await sio.emit('cad_data', result)



            # Save to Project



            if 'file_path' in result:



                saved_path = audio_loop.project_manager.save_cad_artifact(result['file_path'], prompt)



                if saved_path:



                    print(f"[SERVER] Saved iterated CAD to {saved_path}")







            await sio.emit('status', {'msg': 'Design updated'})



        else:



            await sio.emit('error', {'msg': 'Failed to update design'})



            



    except Exception as e:



        print(f"Error iterating CAD: {e}")



        await sio.emit('error', {'msg': f"Iteration Error: {str(e)}"})







@sio.event



async def generate_cad(sid, data):



    # data: { prompt: "make a cube" }



    prompt = data.get('prompt')



    print(f"Received generate_cad request: '{prompt}'")



    



    if not audio_loop or not audio_loop.cad_agent:



        await sio.emit('error', {'msg': "CAD Agent not available"})



        return







    try:



        await sio.emit('status', {'msg': 'Generating new design...'})



        await sio.emit('cad_status', {'status': 'generating'})



        



        # Use generate_prototype based on prompt with project path



        cad_output_dir = str(audio_loop.project_manager.get_current_project_path() / "cad")



        result = await audio_loop.cad_agent.generate_prototype(prompt, output_dir=cad_output_dir)



        



        if result:



            info = f"{len(result.get('data', ''))} bytes (STL)"



            print(f"Sending newly generated CAD data: {info}")



            await sio.emit('cad_data', result)











            # Save to Project



            if 'file_path' in result:



                saved_path = audio_loop.project_manager.save_cad_artifact(result['file_path'], prompt)



                if saved_path:



                    print(f"[SERVER] Saved generated CAD to {saved_path}")







            await sio.emit('status', {'msg': 'Design generated'})



        else:



            await sio.emit('error', {'msg': 'Failed to generate design'})



            



    except Exception as e:



        print(f"Error generating CAD: {e}")



        await sio.emit('error', {'msg': f"Generation Error: {str(e)}"})







@sio.event



async def prompt_web_agent(sid, data):



    # Old clients must update instead of silently calling nonexistent run().



    # Gemini voice automation still uses WebAgent.run_task separately.



    if not isinstance(data, dict) or not data.get('session_id'):



        await sio.emit('error', {'msg': 'Update SPARK and reopen WEB_AGENT_VIEW to start a local browser session.'}, room=sid)



        return



    await browser_sessions.command(sid, data)







@sio.event



async def discover_printers(sid):



    print("Received discover_printers request")



    



    # If audio_loop isn't ready yet, return saved printers from settings



    if not audio_loop or not audio_loop.printer_agent:



        saved_printers = SETTINGS.get("printers", [])



        if saved_printers:



            # Convert saved printers to the expected format



            printer_list = []



            for p in saved_printers:



                printer_list.append({



                    "name": p.get("name", p["host"]),



                    "host": p["host"],



                    "port": p.get("port", 80),



                    "printer_type": p.get("type", "unknown"),



                    "camera_url": p.get("camera_url")



                })



            print(f"[SERVER] Returning {len(printer_list)} saved printers (audio_loop not ready)")



            await sio.emit('printer_list', printer_list)



            return



        else:



            await sio.emit('printer_list', [])



            await sio.emit('status', {'msg': "Connect to SPARK to enable printer discovery"})



            return



        



    try:



        printers = await audio_loop.printer_agent.discover_printers()



        await sio.emit('printer_list', printers)



        await sio.emit('status', {'msg': f"Found {len(printers)} printers"})



    except Exception as e:



        print(f"Error discovering printers: {e}")



        await sio.emit('error', {'msg': f"Printer Discovery Failed: {str(e)}"})







@sio.event



async def add_printer(sid, data):



    # data: { host: "192.168.1.50", name: "My Printer", type: "moonraker" }



    raw_host = data.get('host')



    name = data.get('name') or raw_host



    ptype = data.get('type', "moonraker")



    



    # Parse port if present



    if ":" in raw_host:



        host, port_str = raw_host.split(":")



        port = int(port_str)



    else:



        host = raw_host



        port = 80



    



    print(f"Received add_printer request: {host}:{port} ({ptype})")



    



    if not audio_loop or not audio_loop.printer_agent:



        await sio.emit('error', {'msg': "Printer Agent not available"})



        return



        



    try:



        # Add manually



        camera_url = data.get('camera_url')



        printer = audio_loop.printer_agent.add_printer_manually(name, host, port=port, printer_type=ptype, camera_url=camera_url)



        



        # Save to settings



        new_printer_config = {



            "name": name,



            "host": host,



            "port": port,



            "type": ptype,



            "camera_url": camera_url



        }



        



        # Check if already exists to avoid duplicates



        exists = False



        for p in SETTINGS.get("printers", []):



            if p["host"] == host and p["port"] == port:



                exists = True



                break



        



        if not exists:



            if "printers" not in SETTINGS:



                SETTINGS["printers"] = []



            SETTINGS["printers"].append(new_printer_config)



            save_settings()



            print(f"[SERVER] Saved printer {name} to settings.")



        



        # Probe to confirm/correct type



        print(f"Probing {host} to confirm type...")



        # Try port 7125 (Moonraker) and 4408 (Fluidd/K1) 



        ports_to_try = [80, 7125, 4408]



        



        actual_type = "unknown"



        for port in ports_to_try:



             found_type = await audio_loop.printer_agent._probe_printer_type(host, port)



             if found_type.value != "unknown":



                 actual_type = found_type



                 # Update port if different



                 if port != 80:



                     printer.port = port



                 break



        



        if actual_type != "unknown" and actual_type != printer.printer_type:



             printer.printer_type = actual_type



             print(f"Corrected type to {actual_type.value} on port {printer.port}")



             



        # Refresh list for everyone



        printers = [p.to_dict() for p in audio_loop.printer_agent.printers.values()]



        await sio.emit('printer_list', printers)



        await sio.emit('status', {'msg': f"Added printer: {name}"})



        



    except Exception as e:



        print(f"Error adding printer: {e}")



        await sio.emit('error', {'msg': f"Failed to add printer: {str(e)}"})







@sio.event



async def print_stl(sid, data):



    print(f"Received print_stl request: {data}")



    # data: { stl_path: "path/to.stl" | "current", printer: "name_or_ip", profile: "optional" }



    



    if not audio_loop or not audio_loop.printer_agent:



        await sio.emit('error', {'msg': "Printer Agent not available"})



        return



        



    try:



        stl_path = data.get('stl_path', 'current')



        printer_name = data.get('printer')



        profile = data.get('profile')



        



        if not printer_name:



             await sio.emit('error', {'msg': "No printer specified"})



             return



             



        await sio.emit('status', {'msg': f"Preparing print for {printer_name}..."})



        



        # Get current project path for resolution



        current_project_path = None



        if audio_loop and audio_loop.project_manager:



            current_project_path = str(audio_loop.project_manager.get_current_project_path())



            print(f"[SERVER DEBUG] Using project path: {current_project_path}")







        # Resolve STL path before slicing so we can preview it



        resolved_stl = audio_loop.printer_agent._resolve_file_path(stl_path, current_project_path)



        



        if resolved_stl and os.path.exists(resolved_stl):



            # Open the STL in the CAD module for preview



            try:



                import base64



                with open(resolved_stl, 'rb') as f:



                    stl_data = f.read()



                stl_b64 = base64.b64encode(stl_data).decode('utf-8')



                stl_filename = os.path.basename(resolved_stl)



                



                print(f"[SERVER] Opening STL in CAD module: {stl_filename}")



                await sio.emit('cad_data', {



                    'format': 'stl',



                    'data': stl_b64,



                    'filename': stl_filename



                })



            except Exception as e:



                print(f"[SERVER] Warning: Could not preview STL: {e}")



        



        # Progress Callback



        async def on_slicing_progress(percent, message):



            await sio.emit('slicing_progress', {



                'printer': printer_name,



                'percent': percent,



                'message': message



            })



            if percent < 100:



                 await sio.emit('status', {'msg': f"Slicing: {percent}%"})







        result = await audio_loop.printer_agent.print_stl(



            stl_path, 



            printer_name, 



            profile,



            progress_callback=on_slicing_progress,



            root_path=current_project_path



        )



        



        await sio.emit('print_result', result)



        await sio.emit('status', {'msg': f"Print Job: {result.get('status', 'unknown')}"})



        



    except Exception as e:



        print(f"Error printing STL: {e}")



        await sio.emit('error', {'msg': f"Print Failed: {str(e)}"})







@sio.event



async def get_slicer_profiles(sid):



    """Get available OrcaSlicer profiles for manual selection."""



    print("Received get_slicer_profiles request")



    if not audio_loop or not audio_loop.printer_agent:



        await sio.emit('error', {'msg': "Printer Agent not available"})



        return



    



    try:



        profiles = audio_loop.printer_agent.get_available_profiles()



        await sio.emit('slicer_profiles', profiles)



    except Exception as e:



        print(f"Error getting slicer profiles: {e}")



        await sio.emit('error', {'msg': f"Failed to get profiles: {str(e)}"})







@sio.event



async def control_kasa(sid, data):



    # data: { ip, action: "on"|"off"|"brightness"|"color", value: ... }



    ip = data.get('ip')



    action = data.get('action')



    print(f"Kasa Control: {ip} -> {action}")



    



    try:



        success = False



        if action == "on":



            success = await kasa_agent.turn_on(ip)



        elif action == "off":



            success = await kasa_agent.turn_off(ip)



        elif action == "brightness":



            val = data.get('value')



            success = await kasa_agent.set_brightness(ip, val)



        elif action == "color":



            # value is {h, s, v} - convert to tuple for set_color



            h = data.get('value', {}).get('h', 0)



            s = data.get('value', {}).get('s', 100)



            v = data.get('value', {}).get('v', 100)



            success = await kasa_agent.set_color(ip, (h, s, v))



        



        if success:



            await sio.emit('kasa_update', {



                'ip': ip,



                'is_on': True if action == "on" else (False if action == "off" else None),



                'brightness': data.get('value') if action == "brightness" else None,



            })



 



        else:



             await sio.emit('error', {'msg': f"Failed to control device {ip}"})







    except Exception as e:



         print(f"Error controlling kasa: {e}")



         await sio.emit('error', {'msg': f"Kasa Control Error: {str(e)}"})







@sio.event



async def get_settings(sid):



    await sio.emit('settings', SETTINGS)







@sio.event



async def update_settings(sid, data):



    if not isinstance(data, dict):



        return



    if 'pc_autonomy_enabled' in data:



        if (type(data['pc_autonomy_enabled']) is not bool or not workspace_client_allowed(



                sio.get_environ(sid), data.get('workspace_token'),



                os.environ.get('SPARK_WORKSPACE_TOKEN'))



                or (SETTINGS.get('face_auth_enabled', False)



                    and not (authenticator and authenticator.authenticated))):



            await sio.emit('error', {'msg': 'Change PC autonomy from the authenticated Spark cockpit.'}, room=sid)



            return



        SETTINGS['pc_autonomy_enabled'] = data['pc_autonomy_enabled']



    # Generic update



    print('Updating settings keys:', sorted(k for k in data if k != 'workspace_token'))



    



    # Handle specific keys if needed



    if "tool_permissions" in data:



        SETTINGS["tool_permissions"].update(data["tool_permissions"])



        if audio_loop:



            audio_loop.update_permissions(SETTINGS["tool_permissions"])



            



    if "face_auth_enabled" in data:



        SETTINGS["face_auth_enabled"] = data["face_auth_enabled"]



        # If turned OFF, maybe emit auth status true?



        if not data["face_auth_enabled"]:



             await sio.emit('auth_status', {'authenticated': True})



             # Stop auth loop if running?



             if authenticator:



                 authenticator.stop() 







    if "camera_flipped" in data:



        SETTINGS["camera_flipped"] = data["camera_flipped"]



        print(f"[SERVER] Camera flip set to: {data['camera_flipped']}")







    save_settings()



    # Broadcast new full settings



    await sio.emit('settings', SETTINGS)











# Deprecated/Mapped for compatibility if frontend still uses specific events



@sio.event



async def get_tool_permissions(sid):



    await sio.emit('tool_permissions', SETTINGS["tool_permissions"])







@sio.event



async def update_tool_permissions(sid, data):



    print(f"Updating permissions (legacy event): {data}")



    SETTINGS["tool_permissions"].update(data)



    save_settings()



    



    if audio_loop:



        audio_loop.update_permissions(SETTINGS["tool_permissions"])



    # Broadcast update to all



    await sio.emit('tool_permissions', SETTINGS["tool_permissions"])







if __name__ == "__main__":



    uvicorn.run(



        "server:app_socketio",



        host="127.0.0.1",



        port=int(os.environ.get("SPARK_BACKEND_PORT") or "8000"),



        reload=False, # Reload enabled causes spawn of worker which might miss the event loop policy patch



        loop="spark_windows_asyncio:create_loop",



        reload_excludes=["temp_cad_gen.py", "output.stl", "*.stl"]



    )
