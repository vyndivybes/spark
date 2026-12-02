import {NODE_COLORS} from './brainGalaxy.mjs';

const vertexSource = `
attribute vec3 position;
uniform vec4 rotation;
uniform vec2 scale;
uniform vec2 center;
uniform float size;
void main() {
    float x = position.x * rotation.x - position.z * rotation.y;
    float z = position.x * rotation.y + position.z * rotation.x;
    float y = position.y * rotation.z - z * rotation.w;
    float depth = position.y * rotation.w + z * rotation.z;
    vec2 point = center + vec2(x, y) * scale * (3.8 / (3.8 - depth));
    gl_Position = vec4(point, 0.0, 1.0);
    gl_PointSize = size;
}`;

const fragmentSource = `
precision mediump float;
uniform vec4 color;
void main() { gl_FragColor = color; }
`;

export function createFullBrainRenderer(canvas, {nodes, edges, groups}) {
    const gl = canvas.getContext('webgl', {alpha:true, antialias:false, premultipliedAlpha:false});
    if (!gl) return null;
    const program = gl.createProgram();
    const shaders = [];
    const buffers = [];
    const dispose = () => {
        for (const buffer of buffers) gl.deleteBuffer(buffer);
        for (const shader of shaders) gl.deleteShader(shader);
        gl.deleteProgram(program);
    };
    for (const [type, source] of [[gl.VERTEX_SHADER, vertexSource], [gl.FRAGMENT_SHADER, fragmentSource]]) {
        const shader = gl.createShader(type);
        shaders.push(shader);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        dispose();
        return null;
    }
    gl.useProgram(program);
    const position = gl.getAttribLocation(program, 'position');
    const uniforms = Object.fromEntries(['rotation', 'scale', 'center', 'size', 'color']
        .map(name => [name, gl.getUniformLocation(program, name)]));
    gl.enableVertexAttribArray(position);
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const store = (points, mode, color) => {
        const buffer = gl.createBuffer();
        buffers.push(buffer);
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(points.flatMap(({x,y,z}) => [x,y,z])), gl.STATIC_DRAW);
        return {buffer, mode, color, count:points.length};
    };
    const layers = [
        store(edges.flatMap(({s,t}) => [nodes[s],nodes[t]]), gl.LINES, [.29,.53,.71,.018]),
        ...groups.map((type, index) => {
            const rgb = (NODE_COLORS[type] || '#a4c9de').slice(1).match(/../g).map(hex => parseInt(hex,16)/255);
            return store(nodes.filter(node => node.group===index), gl.POINTS, [...rgb,.37]);
        }),
    ];
    return {
        draw({width,height,scale,cx,cy,px,py,rotation}) {
            if (gl.isContextLost()) return false;
            gl.viewport(0,0,canvas.width,canvas.height);
            gl.clear(gl.COLOR_BUFFER_BIT);
            gl.uniform4fv(uniforms.rotation, rotation);
            gl.uniform2f(uniforms.scale, 2*scale/width, -2*scale/height);
            gl.uniform2f(uniforms.center, 2*(cx+px*13)/width-1, 1-2*(cy+py*9)/height);
            gl.uniform1f(uniforms.size, Math.min(3, canvas.width/width));
            for (const {buffer,mode,color,count} of layers) {
                gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
                gl.vertexAttribPointer(position, 3, gl.FLOAT, false, 0, 0);
                gl.uniform4fv(uniforms.color, color);
                gl.drawArrays(mode, 0, count);
            }
            return true;
        },
        dispose,
    };
}
