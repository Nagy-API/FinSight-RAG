/* Fin, an anglerfish. His body is a distance field drawn by the GPU, and his lamp is the light that shines on it.
   One model unit is 50 of his own pixels; x points to his nose, y up, z to his side. */
const VERTEX = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
const FRAGMENT = `
precision highp float;
uniform vec2 size; uniform float unit, time, wag, gape, lid, lamp, sad, pulse; uniform vec3 F, L, bulb, look, bars;
float ell(vec3 p, vec3 r){ float a=length(p/r), b=length(p/(r*r)); return a*(a-1.)/b; }
float smin(float a, float b, float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
float hash(float n){ return fract(sin(n*91.7)*4375.5); }
mat2 rot(float a){ float s=sin(a), c=cos(a); return mat2(c,-s,s,c); }
vec3 bend(vec3 p){ float b=smoothstep(.1,-2.4,p.x); p.z-=b*b*wag*.95; return p; }
float lip(float z){ return -.2+(sad>.5?-.16:.2)*z*z; }
float mouth(vec3 p){ return ell(p-vec3(1.02,lip(p.z),0.),vec3(.86,.075+.42*gape,.98)); }
float body(vec3 p){
  float d=ell(p-vec3(0.,.05,0.),vec3(1.16,.95,.88));
  d=smin(d,ell(p-vec3(.36,-.46-.16*gape,0.),vec3(1.,.55,.86)),.28);
  d=smin(d,ell(p-vec3(-1.2,.02,0.),vec3(.78,.32,.2)),.5);
  vec3 q=vec3(p.xy,abs(p.z)); d=smin(d,length(q-vec3(.6,.56,.46))-.36,.18);
  float m=mouth(p); float k=max(.07-abs(-m-d),0.)/.07; return max(d,-m)+k*k*.07*.25;
}
float tooth(vec3 q, float len, float r){ float t=clamp(q.y/len,0.,1.); return length(q-vec3(0.,t*len,0.))-mix(r,.012,t); }
float teeth(vec3 p){
  float a=atan(p.z,p.x-.1), h=.075+.42*gape;
  float n=clamp(floor(a/.34+.5),-3.,3.), e=n*.34; vec3 b=vec3(.1+1.11*cos(e),0.,.86*sin(e)); b.y=lip(b.z)-h-.05;
  float d=tooth(p-b,.24+.2*hash(n+4.),.07);
  n=clamp(floor(a/.34),-3.,2.); e=(n+.5)*.34; b=vec3(.1+.97*cos(e),0.,.8*sin(e)); b.y=lip(b.z)+h+.05; vec3 q=p-b; q.y=-q.y;
  return min(d,tooth(q,.17+.15*hash(n+9.),.06));
}
float eyes(vec3 p){ return length(vec3(p.xy,abs(p.z))-vec3(.76,.54,.5))-.335; }
float chart(vec3 p){
  float d=9.; for(int i=0;i<3;i++){ float h=i==0?bars.x:i==1?bars.y:bars.z; vec3 q=abs(p-vec3(-.78+float(i)*.4,.62+h*.5+(i==1?.1:i==2?.12:0.),0.))-vec3(.1,h*.5+.1,.07); d=min(d,length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-.055);} return d;
}
float fins(vec3 p){
  vec3 q=p-vec3(-1.78,.02,0.); q.xz=rot(wag*.7)*q.xz; q.y=abs(q.y); q.xy=rot(.78)*q.xy;
  float d=ell(q-vec3(-.46,-.02,0.),vec3(.66,.25,.05));
  q=vec3(p.xy,abs(p.z))-vec3(-.02,-.3,.8); q.xz=rot(-.75-.28*sin(time*4.))*q.xz; q.xy=rot(-.35)*q.xy;
  return min(d,ell(q-vec3(-.34,0.,0.),vec3(.46,.25,.05)));
}
float map(vec3 p){ p=bend(p); float d=min(body(p),eyes(p)); d=min(d,teeth(p)*.85); d=min(d,chart(p)); return min(d,fins(p)*.8); }
vec3 view(vec3 v){ return vec3(dot(v,F),v.y,dot(v,L)); }
float spots(vec3 p){ vec3 g=p*3.1, i=floor(g), f=fract(g)-.5; float h=hash(dot(i,vec3(1.,57.,113.))); return h>.72?smoothstep(.36,.26,length(f+vec3(h-.86))):0.; }
void main(){
  vec2 uv=(gl_FragCoord.xy-size*.5)/unit; vec3 ro=view(vec3(uv,3.2)), rd=view(vec3(0.,0.,-1.));
  float t=0., d=0., near=9.; bool hit=false;
  for(int i=0;i<56;i++){ d=map(ro+rd*t); near=min(near,d); if(d<.004){hit=true;break;} t+=d*.92; if(t>6.4)break; }
  if(!hit){ gl_FragColor=vec4(0.); return; }
  vec3 w=ro+rd*t; vec2 e=vec2(.006,-.006);
  vec3 n=normalize(e.xyy*map(w+e.xyy)+e.yyx*map(w+e.yyx)+e.yxy*map(w+e.yxy)+e.xxx*map(w+e.xxx));
  vec3 p=bend(w); float dB=body(p), dE=eyes(p), dT=teeth(p), dC=chart(p), dF=fins(p);
  vec3 col=vec3(1.,.38,.56), glow=vec3(0.); float gloss=.5, wrap=.45;
  float best=min(min(dB,dE),min(min(dT,dC),dF));
  if(best==dE){
    vec3 c=vec3(.76,.54,p.z>0.?.5:-.5), r=normalize(p-c); col=vec3(1.,.97,.93); gloss=1.;
    vec3 g=normalize(look+vec3(.35,0.,p.z>0.?.28:-.28)); float a=dot(r,g);
    col=mix(col,vec3(.13,.02,.2),smoothstep(.815,.835,a)); glow=vec3(1.)*smoothstep(.985,.99,dot(r,normalize(g+vec3(0.,.42,0.))))*.9;
    if(r.y>1.-2.*lid||r.y<-.86){ col=vec3(.93,.27,.48); glow*=0.; gloss=.5; }
    glow+=col*.16;
  } else if(best==dT){ col=vec3(1.,.96,.86); gloss=.9; glow=col*.12; }
  else if(best==dC){ col=vec3(.95,1.,.42); glow=col*.3; }
  else if(best==dF){ float r=p.x<-1.4?atan(p.y,p.x+1.5):atan(p.y+.3,p.x+.1); col=mix(vec3(.86,.16,.42),vec3(1.,.45,.6),.5+.5*sin(r*26.)); wrap=.85; }
  else {
    if(mouth(p)<.03){ col=mix(vec3(.26,.02,.13),vec3(.95,.3,.42),smoothstep(-.45,-.62,p.y)*step(.2,gape)); gloss=.7; }
    else {
      col=mix(col,vec3(.8,.14,.45),smoothstep(.1,.95,p.y)*.75); col=mix(col,vec3(1.,.77,.79),smoothstep(-.32,-.72,p.y));
      col=mix(col,vec3(.68,.08,.4),spots(p+3.)*smoothstep(-.1,.4,p.y)*.7);
      float x=p.x+1.45, k=floor(x/.23); vec2 q=vec2(fract(x/.23)-.5,(p.y+.02-.1*sin(p.x*2.))/.23);
      if(k>=0.&&k<6.) glow+=vec3(.95,1.,.42)*smoothstep(.24,.13,length(q))*(.35+.9*pow(.5+.5*sin(time*5.-k*.9),4.)*pulse)*(.3+.7*lamp);
    }
  }
  vec3 l=bulb-w; float far=length(l); l/=far;
  float dif=max(0.,(dot(n,l)+wrap)/(1.+wrap)), ao=clamp(.35+map(w+n*.16)/.16*.65,0.,1.);
  vec3 h=normalize(l-rd); float spec=pow(max(dot(n,h),0.),48.)*gloss, rim=pow(1.-max(dot(n,-rd),0.),3.);
  vec3 lit=col*(vec3(.36,.24,.46)*(.55+.45*n.y)+.12)*ao;
  lit+=col*vec3(1.12,1.06,.82)*dif*lamp*ao*1.75/(1.+.16*far*far);
  lit+=vec3(1.,1.,.75)*spec*lamp*.8+vec3(.62,.3,.85)*rim*.42*ao+glow;
  gl_FragColor=vec4(min(lit,1.),1.);
}`;

const W = 5.4, H = 3.9;   // the box around his body, in model units
let gl, canvas, u = {}, quality = 1.3, slow = 0;

export function wakeFin() {   // returns false where the GPU cannot draw him
  canvas = document.createElement('canvas'); gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true });
  if (!gl) return false;
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(type); gl.shaderSource(s, source); gl.compileShader(s); gl.attachShader(program, s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.warn(gl.getShaderInfoLog(s)); }
  gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) { gl = null; return false; }
  gl.useProgram(program); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(program, 0, 'p'); gl.vertexAttribPointer(gl.getAttribLocation(program, 'p'), 2, gl.FLOAT, false, 0, 0);
  for (const n of ['size', 'unit', 'time', 'wag', 'gape', 'lid', 'lamp', 'sad', 'pulse', 'F', 'L', 'bulb', 'look', 'bars']) u[n] = gl.getUniformLocation(program, n);
  canvas.addEventListener('webglcontextlost', () => { gl = null; });
  return true;
}
export function tuneFin(frame) {   // fewer pixels when frames take too long
  slow = frame > .026 ? slow + 1 : Math.max(0, slow - .5); if (slow > 24 && quality > .55) { quality *= .8; slow = 0; }
}

/* o: x, y, s, face (-1..1), tilt, time, wag, gape, lid, lamp, sad, pulse, look [x, y] in pixels, bulb [x, y] from his own frame */
export function drawFin(c, o) {
  const turn = (1 - o.face) / 2 * (Math.PI - 1.16) + .58, f = [Math.cos(turn), 0, Math.sin(turn)], side = [-f[2], 0, f[0]], [bx, by] = o.bulb;
  c.save(); c.translate(o.x, o.y); c.scale(o.s, o.s); c.rotate(o.tilt);
  if (gl) {
    const px = 50 * o.s * quality, w = Math.min(1500, Math.ceil(W * px)), h = Math.min(1100, Math.ceil(H * px)), m = Math.hypot(...o.look, 220), v = [o.look[0] / m, -o.look[1] / m, .62];
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    gl.viewport(0, 0, w, h); gl.uniform2f(u.size, w, h); gl.uniform1f(u.unit, w / W);
    for (const n of ['time', 'wag', 'gape', 'lid', 'lamp', 'sad', 'pulse']) gl.uniform1f(u[n], o[n]);
    // F and L turn a view vector into his own space; look and bulb are sent in that space already
    const own = a => [a[0] * f[0] + a[2] * f[2], a[1], a[0] * side[0] + a[2] * side[2]];
    gl.uniform3f(u.F, ...f); gl.uniform3f(u.L, ...side); gl.uniform3f(u.look, ...own(v)); gl.uniform3f(u.bulb, ...own([bx / 50, -by / 50, .75]));
    const up = (o.face + 1) / 2; gl.uniform3f(u.bars, .75 - up * .45, .52, .3 + up * .45);   // the chart always rises to the right
    gl.drawArrays(gl.TRIANGLES, 0, 3); c.drawImage(canvas, -W * 25, -H * 25, W * 50, H * 50);
  } else plain(c, o, f[0]);
  // the stalk, thick at his forehead and thin at the lamp
  const ax = 22 * f[0], ay = -46, qx = ax + 6 * f[0], qy = Math.min(ay, by) - 34, dot = t => [(1 - t) ** 2 * ax + 2 * t * (1 - t) * qx + t * t * bx, (1 - t) ** 2 * ay + 2 * t * (1 - t) * qy + t * t * (by - 4)];
  c.lineCap = 'round';
  for (const [grow, shift, color] of [[0, 0, '#8f1c50'], [-1.6, -.5, '#e2437a'], [-4.2, -1.3, o.lamp > .3 ? '#ffb3c4' : '#ea5c8c']]) { c.strokeStyle = color; for (let i = 0; i < 22; i++) { const width = 8.5 - i * .2 + grow; if (width <= 0) break; const a = dot(i / 22), b = dot((i + 1) / 22); c.lineWidth = width; c.beginPath(); c.moveTo(a[0] + shift, a[1] + shift); c.lineTo(b[0] + shift, b[1] + shift); c.stroke(); } }
  const on = o.lamp, ball = c.createRadialGradient(bx - 3, by - 4, 1, bx, by, 12); ball.addColorStop(0, on > .3 ? '#ffffff' : '#a893b4'); ball.addColorStop(.55, on > .3 ? '#f6ff8a' : '#7a6389'); ball.addColorStop(1, on > .3 ? '#d8ea35' : '#58436a');
  c.fillStyle = ball; c.beginPath(); c.arc(bx, by, 11.5, 0, 7); c.fill();
  c.restore();
}
function plain(c, o, fx) {   // a flat Fin, for browsers without WebGL
  const f = Math.abs(fx) < .2 ? .2 * Math.sign(fx || 1) : fx; c.save(); c.scale(f, 1);
  c.fillStyle = '#d32b63'; c.save(); c.translate(-62, 0); c.rotate(o.wag * .5); c.beginPath(); c.moveTo(8, -9); c.bezierCurveTo(-18, -14, -30, -46, -52, -44); c.quadraticCurveTo(-34, 0, -50, 46); c.bezierCurveTo(-28, 46, -18, 16, 8, 11); c.fill(); c.restore();
  c.fillStyle = '#f3ff6b'; [15, 27, 41].forEach((h, i) => { c.beginPath(); c.roundRect(-44 + i * 21, -38 - h, 15, h + 16, 5); c.fill(); });
  c.fillStyle = '#ff6a97'; c.beginPath(); c.ellipse(0, 0, 68, 48, 0, 0, 7); c.fill();
  c.fillStyle = '#4a0726'; c.beginPath(); c.ellipse(46, 12, 24, 4 + o.gape * 18, 0, 0, 7); c.fill();
  c.fillStyle = '#fff'; c.beginPath(); c.arc(30, -18, 17, 0, 7); c.fill(); c.fillStyle = '#25093f'; c.beginPath(); c.arc(35, -17, 9, 0, 7); c.fill();
  if (o.lid > .1) { c.fillStyle = '#d32b63'; c.beginPath(); c.save(); c.arc(30, -18, 17.5, 0, 7); c.clip(); c.fillRect(10, -38, 42, 38 * o.lid); c.restore(); }
  c.restore();
}
