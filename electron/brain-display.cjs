const path = require('node:path');
const fs = require('node:fs/promises');
const {execFile} = require('node:child_process');
const {promisify} = require('node:util');
const run = promisify(execFile);
const graphFile = dataRoot => path.join(dataRoot, 'graphify', 'spark-vaos-vyndios.json');
let cachedGraph;

async function readGraph(dataRoot) {
    const file = graphFile(dataRoot);
    const info = await fs.stat(file);
    if (!cachedGraph || cachedGraph.file !== file || cachedGraph.stamp !== info.mtimeMs) {
        const graph = JSON.parse(await fs.readFile(file, 'utf8'));
        if (!Array.isArray(graph.nodes) || !graph.nodes.length || !Array.isArray(graph.links)) {
            throw Error('Invalid local Graphify graph.');
        }
        cachedGraph = {file, stamp: info.mtimeMs, modifiedAt: info.mtime.toISOString(), graph,
            byId: new Map(graph.nodes.map(node => [node.id, node]))};
    }
    return cachedGraph;
}

function describeNode(node) {
    return {id: node.id, label: node.label || node.id,
        detail: [node.repo, node.source_file, node.source_location].filter(Boolean).join(' · ')};
}

async function readCockpitNodes(root, {dataRoot, python}, request) {
    const {source, query = '', cursor = '', id = ''} = request || {};
    const validText = (value, max) => typeof value === 'string' && value.length <= max && !/[\x00-\x1f]/.test(value);
    if (!validText(query, 500) || !validText(cursor, 2048) || !validText(id, 512)) {
        throw Error('Invalid cockpit inventory request.');
    }
    if (source === 'graphify') {
        const {graph, byId} = await readGraph(dataRoot);
        const offset = Number(cursor);
        if (!Number.isSafeInteger(offset) || offset < 0) throw Error('Invalid graph page.');
        let matches;
        if (id) {
            const linked = new Set();
            for (const edge of graph.links) {
                if (edge.source === id) linked.add(edge.target);
                if (edge.target === id) linked.add(edge.source);
            }
            matches = [...linked].map(target => byId.get(target)).filter(Boolean);
        } else {
            const words = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
            matches = words.length ? graph.nodes.filter(node => {
                const text = [node.label, node.repo, node.source_file, node.id].join(' ').toLowerCase();
                return words.every(word => text.includes(word));
            }) : graph.nodes;
        }
        const limit = 60;
        return {nodes: matches.slice(offset, offset + limit).map(describeNode), total: matches.length,
            next: offset + limit < matches.length ? String(offset + limit) : ''};
    }
    if (source !== 'gmail' && source !== 'google-drive') throw Error('Unknown cockpit inventory source.');
    const {stdout} = await run(python || 'python', [
        path.join(root, 'backend', 'spark_cockpit_google.py'), JSON.stringify({source, query, cursor, id}),
    ], {windowsHide:true, timeout:125000, maxBuffer:1_000_000});
    return JSON.parse(stdout);
}

async function readLocalRecords(root, {dataRoot, python=process.env.SPARK_PYTHON||'python', vayuDataRoot}={}) {
    if(!dataRoot) throw Error('Local workspace storage is unavailable.');
    const args=[path.join(root,'backend','spark_local_records.py'),'--data-root',dataRoot];
    if(vayuDataRoot) args.push('--vayu-data-root',vayuDataRoot);
    const {stdout}=await run(python,args,{windowsHide:true,timeout:15000,maxBuffer:2_000_000,env:{...process.env,PYTHONIOENCODING:'utf-8'}});
    const data=JSON.parse(stdout);
    if(!Array.isArray(data.records)||!Array.isArray(data.spaces))throw Error('Invalid local records.');
    return data;
}
function recordsGraph(data) {
    const nodes=[],edges=[];
    for(const space of data.spaces) {
        const records=data.records.filter(r=>r.space===space.id);
        if(!records.length)continue;
        const parent='space:'+space.id;
        nodes.push({id:parent,label:space.label,type:'project'});
        for(const record of records.slice(0,200)) {
            nodes.push({id:record.id,label:record.title,type:record.kind});
            edges.push({source:parent,target:record.id});
        }
    }
    return {nodes,edges,source:data.source,modifiedAt:data.readAt,totalNodes:nodes.length,totalEdges:edges.length};
}
function fullGraphifyDisplay(graph, modifiedAt) {
    const operatingNodes = [
        {id: 'gmail', label: 'Gmail', file: 'backend/spark_google_mcp.py', symbol: 'GoogleReader'},
        {id: 'google-drive', label: 'Google Drive', file: 'backend/spark_google_mcp.py', symbol: 'GoogleReader'},
        {id: 'calendar', label: 'Google Calendar', file: 'backend/spark_google_mcp.py', symbol: 'GoogleReader'},
        {id: 'vedm', label: 'VEDM', file: 'electron/business-portals.cjs', symbol: 'createBusinessPortals()'},
        {id: 'agent-runs', label: 'AI Agent Runs', type: 'operation', file: 'backend/spark_agent_runtimes.py', symbol: 'AgentRuntimes'},
        {id: 'react', label: 'ReAct Agent', type: 'operation', file: 'backend/spark_agent_runtimes.py', symbol: 'ReActRuntime', uses: ['agent-runs', 'snapshots', 'obsidian']},
        {id: 'recursive', label: 'Recursive Agent', type: 'operation', file: 'backend/spark_agent_runtimes.py', symbol: 'RecursiveRuntime', uses: ['agent-runs', 'snapshots', 'obsidian']},
        {id: 'snapshots', label: 'Connector Snapshots', type: 'data', file: 'backend/spark_sync.py', symbol: 'IntegrationSync', uses: ['gmail', 'google-drive', 'calendar']},
        {id: 'obsidian', label: 'Obsidian Notes', type: 'data', file: 'backend/spark_obsidian_integration.py'},
        {id: 'digest', label: 'Morning Digest', type: 'operation', file: 'backend/spark_morning_digest.py', symbol: 'DigestEngine', uses: ['gmail', 'google-drive', 'calendar']},
        {id: 'vaos-jarvis', label: 'VAOS Jarvis', type: 'operation', repo: 'vaos', file: 'apps/web/api/adaptive-intelligence.mjs', uses: ['jarvis-graph', 'vaos-commercial', 'vaos-engineering']},
        {id: 'vaos-advisor', label: 'VAOS Business Advisor', type: 'operation', repo: 'vaos', file: 'apps/web/api/business-advisor.mjs', uses: ['vaos-commercial', 'vaos-engineering']},
        {id: 'vaos-agents', label: 'VAOS Eight-Agent Workforce', type: 'operation', repo: 'vaos', file: 'platform/services/eight-agent-operating-service.mjs', uses: ['vaos-mission-store']},
        {id: 'jarvis-graph', label: 'Jarvis Knowledge Graph', type: 'data', repo: 'vaos', file: 'apps/web/lib/jarvis-persistent-graph.mjs'},
        {id: 'vaos-commercial', label: 'VAOS Commercial Data', type: 'data', repo: 'vaos', file: 'apps/web/api/voice-commercial.mjs'},
        {id: 'vaos-engineering', label: 'Engineering Knowledge', type: 'data', repo: 'vaos', file: 'apps/web/api/engineering-knowledge.mjs'},
        {id: 'vaos-mission-store', label: 'VAOS Missions & Evidence', type: 'data', repo: 'vaos', file: 'platform/persistence/supabase-store.mjs'},
        {id: 'vyndi-copilot', label: 'VYNDI VIBPE Copilot', type: 'operation', repo: 'vyndios', file: 'src/lib/vibpe-copilot-2.ts', uses: ['vyndi-operations', 'vyndi-governance', 'vyndi-evidence', 'vyndi-scenarios']},
        {id: 'vyndi-operations', label: 'VYNDI Operational Records', type: 'data', repo: 'vyndios', file: 'src/lib/vibpe-operational-queries.ts'},
        {id: 'vyndi-governance', label: 'VYNDI Governance Evidence', type: 'data', repo: 'vyndios', file: 'src/lib/vibpe-governance-queries.ts'},
        {id: 'vyndi-evidence', label: 'VYNDI Repository Knowledge', type: 'data', repo: 'vyndios', file: 'src/lib/vibpe-knowledge-retrieval.ts'},
        {id: 'vyndi-scenarios', label: 'VYNDI Planning Scenarios', type: 'data', repo: 'vyndios', file: 'src/lib/ibpe-scenario-lab.ts'},
        {id: 'business', label: 'VAOS Business Analytics', type: 'analytics', repo: 'vaos', file: 'apps/web/business-analytics.mjs', uses: ['department-reports']},
        {id: 'workforce', label: 'VAOS Workforce Analytics', type: 'analytics', repo: 'vaos', file: 'apps/web/workforce-analytics.mjs', uses: ['workforce-report']},
        {id: 'department-reports', label: 'Department Reports', type: 'data', repo: 'vaos', file: 'apps/web/lib/business-department-summary.mjs'},
        {id: 'workforce-report', label: 'Workforce Period Reports', type: 'data', repo: 'vaos', file: 'apps/web/lib/workforce-period-report.mjs'},
        {id: 'analytics-studio', label: 'VYNDI Analytics Studio', type: 'analytics', repo: 'vyndios', file: 'src/routes/command/analytics-studio.tsx', uses: ['erp', 'actuals', 'supply']},
        {id: 'erp', label: 'ERP Reports', type: 'data', repo: 'vyndios', file: 'src/lib/erp-suite-reports.ts'},
        {id: 'actuals', label: 'Financial Actuals', type: 'data', repo: 'vyndios', file: 'src/lib/actuals-authority.ts'},
        {id: 'supply', label: 'Supply Snapshot', type: 'data', repo: 'vyndios', file: 'src/lib/analytics-supply-authority.ts'},
    ];
    const repositories = {'spark-2':'organization', vaos:'division', vyndios:'project'};
    const nodes = graph.nodes.map(node => ({
        id: node.id, label: node.label || node.id,
        type: repositories[node.repo] || 'document', repo: node.repo,
    }));
    const edges = graph.links.map(({source, target}) => ({source, target}));
    for (const operation of operatingNodes) {
        const id = `connector:${operation.id}`;
        nodes.push({id, label: operation.label, type: operation.type || 'integration', featured: true});
        const symbol = graph.nodes.find(node => node.repo === (operation.repo || 'spark-2') &&
            (!operation.symbol || node.label === operation.symbol) &&
            node.source_file?.replaceAll('\\', '/').endsWith(operation.file));
        if (symbol) edges.push({source: id, target: symbol.id, kind:'data-flow'});
        for (const source of operation.uses || []) {
            edges.push({source: id, target: `connector:${source}`, kind: 'data-flow'});
        }
    }
    return {nodes, edges, modifiedAt, source: 'Full local Graphify network',
        totalNodes: graph.nodes.length, totalEdges: graph.links.length, kind: 'graphify', full: true};
}

async function readBrainDisplay(root, options) {
    if (options?.dataRoot) {
        const local = await readGraph(options.dataRoot).catch(error => {
            if (error.code !== 'ENOENT') throw error;
        });
        if (local) {
            if (options.knownGraph === local.modifiedAt) return null;
            return fullGraphifyDisplay(local.graph, local.modifiedAt);
        }
    }
    return recordsGraph(await readLocalRecords(root, options));
}
module.exports={readBrainDisplay,readLocalRecords,recordsGraph,readCockpitNodes};
