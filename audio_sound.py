"""
Audio Sound
Transmite o som do PC (sites, jogos, musica) para o navegador do celular
pela rede Wi-Fi, usando captura WASAPI loopback do Windows.
"""
import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

import numpy as np
import pyaudiowpatch as pyaudio
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = getattr(sys, "_MEIPASS", HERE)
ASSETS = os.path.join(HERE, "assets") if os.path.isdir(os.path.join(HERE, "assets")) else os.path.join(BASE, "assets")
DATA = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "AudioSound")
CONFIG = os.path.join(DATA, "config.json")
APP_NAME = "Audio Sound"
VERSION = "1.1"
PORT = 8000
CHUNK = 1024

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

clients = {}              # fila -> ip do celular
loop = None
RATE = 48000
level = 0.0               # volume captado do PC (0 a 1)
active_name = ""          # dispositivo que esta fornecendo som agora
last_view = (None, 0.0)   # (ip, quando) do ultimo acesso a pagina
SERVER_ERR = None

PAGE = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#05070D">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" type="image/png" href="/icon-192.png">
<meta name="apple-mobile-web-app-title" content="Audio Sound">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>Audio Sound</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;min-height:100vh;background:#05070D;color:#E8EEFF;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;padding:max(22px,env(safe-area-inset-top)) 20px max(22px,env(safe-area-inset-bottom));display:flex;flex-direction:column;align-items:center}
.wrap{width:100%;max-width:420px;display:flex;flex-direction:column;gap:16px}
header{display:flex;align-items:center;gap:12px;padding:4px 2px}
.mark{width:44px;height:44px;border-radius:12px;background:#1F66F0;display:flex;align-items:center;justify-content:center}
.mark svg{width:26px;height:26px}
.brand{font-size:20px;font-weight:700;letter-spacing:.2px}
.tag{font-size:13px;color:#8A97B5;margin-top:2px}
.card{background:#0C111C;border:1px solid #1A2338;border-radius:16px;padding:20px}
.status{display:flex;align-items:center;justify-content:space-between;gap:10px}
.chip{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:#8A97B5}
.chip i{width:9px;height:9px;border-radius:50%;background:#4A5778;display:inline-block}
.chip.wait{color:#7FB0FF}.chip.wait i{background:#2F7BFF}
.chip.on{color:#4ADE80}.chip.on i{background:#22C55E;box-shadow:0 0 0 4px rgba(34,197,94,.18)}
.stage{display:flex;flex-direction:column;align-items:center;gap:18px;padding:26px 20px 22px}
.ring{position:relative;width:172px;height:172px;display:flex;align-items:center;justify-content:center}
.ring:before,.ring:after{content:"";position:absolute;inset:0;border-radius:50%;border:2px solid #1F66F0;opacity:0;pointer-events:none}
.ring.on:before{animation:pulse 2.4s ease-out infinite}.ring.on:after{animation:pulse 2.4s ease-out 1.2s infinite}
@keyframes pulse{from{transform:scale(.62);opacity:.7}to{transform:scale(1.08);opacity:0}}
#btn{position:relative;z-index:2;cursor:pointer;width:132px;height:132px;border-radius:50%;border:0;background:#1F66F0;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;font-size:14px;font-weight:700;letter-spacing:1.5px;box-shadow:0 8px 28px rgba(31,102,240,.45)}
#btn:active{transform:scale(.97);background:#1A58D6}
#btn svg{width:44px;height:44px}
.eq{height:34px;display:flex;align-items:flex-end;gap:6px}
.eq span{width:6px;height:6px;border-radius:3px;background:#2F7BFF;opacity:.5}
.eq.on span{opacity:1;animation:b .9s ease-in-out infinite alternate}
.eq.on span:nth-child(2){animation-delay:.12s}.eq.on span:nth-child(3){animation-delay:.27s}
.eq.on span:nth-child(4){animation-delay:.41s}.eq.on span:nth-child(5){animation-delay:.2s}
.eq.on span:nth-child(6){animation-delay:.35s}.eq.on span:nth-child(7){animation-delay:.05s}
@keyframes b{from{height:6px}to{height:32px}}
#st{font-size:16px;font-weight:600;text-align:center}
#hint{font-size:13px;color:#8A97B5;text-align:center;min-height:36px;line-height:1.4}
.row{display:flex;flex-direction:column;gap:10px}
.lbl{font-size:12px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:#8A97B5}
input[type=range]{width:100%;height:28px;accent-color:#1F66F0}
.seg{display:flex;background:#05070D;border:1px solid #1A2338;border-radius:10px;padding:3px}
.seg button{flex:1;border:0;background:transparent;color:#8A97B5;font-size:14px;font-weight:600;padding:9px 0;border-radius:8px}
.seg button.on{background:#1F66F0;color:#fff}
.ghost{width:100%;border:1px solid #1A2338;background:transparent;color:#E8EEFF;font-size:14px;font-weight:600;padding:12px;border-radius:10px}
.ghost:active{background:#101828}
.chk{display:flex;align-items:center;gap:10px;font-size:14px;color:#E8EEFF}
.chk input{width:20px;height:20px;accent-color:#1F66F0}
.foot{text-align:center;font-size:12px;color:#5E6B8A;padding:4px 0 8px}
</style></head><body>
<div class="wrap">
<header>
<div class="mark"><svg viewBox="0 0 24 24" fill="#fff" aria-hidden="true"><rect x="3" y="9" width="3" height="6" rx="1.5"/><rect x="8" y="5" width="3" height="14" rx="1.5"/><rect x="13" y="8" width="3" height="8" rx="1.5"/><rect x="18" y="3" width="3" height="18" rx="1.5"/></svg></div>
<div><div class="brand">Audio Sound</div><div class="tag">Som do PC no seu celular</div></div>
</header>
<section class="card stage">
<div class="status" style="width:100%;justify-content:center"><span id="chip" class="chip"><i></i><span id="chipTxt">Desconectado</span></span></div>
<div id="ring" class="ring">
<button id="btn" aria-label="Ouvir o som do PC">
<svg id="icoPlay" viewBox="0 0 24 24" fill="#fff" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>
<svg id="icoStop" viewBox="0 0 24 24" fill="#fff" aria-hidden="true" style="display:none"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
<span id="btnTxt">OUVIR</span>
</button>
</div>
<div id="eq" class="eq" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div>
<div id="st">Toque em OUVIR para começar</div>
<div id="hint">Use o mesmo Wi-Fi do PC e deixe esta tela aberta.</div>
<button id="retry" class="ghost" style="display:none">Tentar de novo agora</button>
</section>
<section class="card row">
<div class="row"><div class="lbl">Volume</div><input id="vol" type="range" min="0" max="100" value="100" aria-label="Volume"></div>
<div class="row"><div class="lbl">Estabilidade</div>
<div class="seg" id="seg"><button data-v="0.08">Rápido</button><button data-v="0.15" class="on">Normal</button><button data-v="0.35">Estável</button></div></div>
<label class="chk"><input type="checkbox" id="awake" checked><span>Manter a tela ligada (o som não corta)</span></label>
<button id="test" class="ghost">Testar som do celular</button>
</section>
<div id="dbg" class="foot" style="color:#8A97B5"></div>
<div class="foot">Para abrir como app: menu do navegador, "Adicionar à tela inicial".<br>Audio Sound 1.0</div>
</div>
<video id="nosleep" playsinline muted loop width="8" height="8" style="position:fixed;left:0;top:0;opacity:.01;pointer-events:none"><source src="data:video/webm;base64,GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwEAAAAAAAJKEU2bdLpNu4tTq4QVSalmU6yBoU27i1OrhBZUrmtTrIHYTbuMU6uEElTDZ1OsggEeTbuMU6uEHFO7a1OsggI07AEAAAAAAABZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmsirXsYMPQkBNgI1MYXZmNjAuMTYuMTAwV0GNTGF2ZjYwLjE2LjEwMESJiECPQAAAAAAAFlSua8GuAQAAAAAAADjXgQFzxYhyOGqd21ZD8JyBACK1nIN1bmSIgQCGhVZfVlA4g4EBI+ODhAvrwgDgibCBQLqBQJqBAhJUw2f8c3OgY8CAZ8iaRaOHRU5DT0RFUkSHjUxhdmY2MC4xNi4xMDBzc9ZjwItjxYhyOGqd21ZD8GfIoUWjh0VOQ09ERVJEh5RMYXZjNjAuMzEuMTAyIGxpYnZweGfIoUWjiERVUkFUSU9ORIeTMDA6MDA6MDEuMDAwMDAwMDAwAB9DtnVAj+eBAKOqgQAAgPACAJ0BKkAAQAAARwiFhYiFhIgCAgAGcDxCYAqyIPcwAP7/q1CAo5aBAMgA0QEAARAQABgAGFgv9AAIjoAAo5aBAZAA0QEAARAQABgAGFgv9AAIjoAAo5aBAlgA0QEAARAQABgAGFgv9AAIjoAAo5aBAyAA0QEAARAQABgAGFgv9AAIjoAAHFO7a5G7j7OBALeK94EB8YIBn/CBAw==" type="video/webm"><source src="data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAAN4bW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAA+gAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAqJ0cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAA+gAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAEAAAABAAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAPoAAAQAAABAAAAAAIabWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAAAoAAAAKABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABxW1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAYVzdGJsAAAAwXN0c2QAAAAAAAAAAQAAALFhdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAAEAAQABIAAAASAAAAAAAAAABFUxhdmM2MC4zMS4xMDIgbGlieDI2NAAAAAAAAAAAAAAAGP//AAAAN2F2Y0MBZAAK/+EAGmdkAAqscgREJsBEAAADAAQAAAMAKDxIlhGAAQAGaOhDssiw/fj4AAAAABBwYXNwAAAAAQAAAAEAAAAUYnRydAAAAAAAABiAAAAYgAAAABhzdHRzAAAAAAAAAAEAAAAFAAAIAAAAABRzdHNzAAAAAAAAAAEAAAABAAAAOGN0dHMAAAAAAAAABQAAAAEAABAAAAAAAQAAKAAAAAABAAAQAAAAAAEAAAAAAAAAAQAACAAAAAAcc3RzYwAAAAAAAAABAAAAAQAAAAUAAAABAAAAKHN0c3oAAAAAAAAAAAAAAAUAAALgAAAADAAAAAwAAAAMAAAADAAAABRzdGNvAAAAAAAAAAEAAAOoAAAAYnVkdGEAAABabWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAbWRpcmFwcGwAAAAAAAAAAAAAAAAtaWxzdAAAACWpdG9vAAAAHWRhdGEAAAABAAAAAExhdmY2MC4xNi4xMDAAAAAIZnJlZQAAAxhtZGF0AAACvAYF//+43EXpvebZSLeWLNgg2SPu73gyNjQgLSBjb3JlIDE2NCByMzEwOCAzMWUxOWY5IC0gSC4yNjQvTVBFRy00IEFWQyBjb2RlYyAtIENvcHlsZWZ0IDIwMDMtMjAyMyAtIGh0dHA6Ly93d3cudmlkZW9sYW4ub3JnL3gyNjQuaHRtbCAtIG9wdGlvbnM6IGNhYmFjPTEgcmVmPTE2IGRlYmxvY2s9MTowOjAgYW5hbHlzZT0weDM6MHgxMzMgbWU9dW1oIHN1Ym1lPTEwIHBzeT0xIHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTEgbWVfcmFuZ2U9MjQgY2hyb21hX21lPTEgdHJlbGxpcz0yIDh4OGRjdD0xIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFfcXBfb2Zmc2V0PS0yIHRocmVhZHM9MSBsb29rYWhlYWRfdGhyZWFkcz0xIHNsaWNlZF90aHJlYWRzPTAgbnI9MCBkZWNpbWF0ZT0xIGludGVybGFjZWQ9MCBibHVyYXlfY29tcGF0PTAgc3RpdGNoYWJsZT0xIGNvbnN0cmFpbmVkX2ludHJhPTAgYmZyYW1lcz04IGJfcHlyYW1pZD0yIGJfYWRhcHQ9MiBiX2JpYXM9MCBkaXJlY3Q9MyB3ZWlnaHRiPTEgb3Blbl9nb3A9MCB3ZWlnaHRwPTIga2V5aW50PTI1MCBrZXlpbnRfbWluPTUgc2NlbmVjdXQ9NDAgaW50cmFfcmVmcmVzaD0wIHJjX2xvb2thaGVhZD02MCByYz1jcmYgbWJ0cmVlPTEgY3JmPTQwLjAgcWNvbXA9MC42MCBxcG1pbj0wIHFwbWF4PTY5IHFwc3RlcD00IGlwX3JhdGlvPTEuNDAgYXE9MToxLjAwAIAAAAAcZYiBAAn//t4jwKYeR0XVc8ZHqGY2Zs/J41mB6QAAAAhBmgiNi/8BMQAAAAhBnhBHEv84IQAAAAgBnhgmi/87oAAAAAgBnhhtS/87oQ==" type="video/mp4"></video>
<script>
let sock = null, ctx = null, gain = null, wake = null, keep = null, out = null;
let nextTime = 0, rate = 48000, lat = 0.15, pkts = 0, pk = 0;
let listening = false, playing = false, wsOpen = false, lastData = 0, attempt = 0, connTimer = null;
const $ = (id) => document.getElementById(id);
const AC = window.AudioContext || window.webkitAudioContext;
const wait = (p, ms) => Promise.race([p, new Promise((r) => setTimeout(r, ms))]);
window.onerror = (m) => { $("hint").textContent = "Erro: " + m; };
$("vol").oninput = () => { if (gain) gain.gain.value = $("vol").value / 100; };
$("btn").onclick = () => { try { if (listening) stop(); else start(); } catch (e) { $("hint").textContent = "Erro: " + (e && e.message ? e.message : e); } };
$("retry").onclick = () => { attempt = 0; connect(); };
document.querySelectorAll("#seg button").forEach((b) => {
  b.onclick = () => {
    lat = parseFloat(b.dataset.v);
    document.querySelectorAll("#seg button").forEach((x) => x.classList.toggle("on", x === b));
  };
});
$("test").onclick = async () => {
  try {
    const c = ctx || new AC();
    await c.resume();
    const o = c.createOscillator(), g = c.createGain();
    o.frequency.value = 660;
    g.gain.value = 0.25 * ($("vol").value / 100);
    o.connect(g); g.connect(c.destination);
    o.start(); o.stop(c.currentTime + 0.6);
    $("hint").textContent = "Se você ouviu o bip, o som do celular está funcionando.";
    if (!ctx) setTimeout(() => c.close(), 900);
  } catch (e) { $("hint").textContent = "Não consegui tocar o bip neste navegador."; }
};
function silentWav() {
  const sr = 8000, n = sr, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
  const w = (o, t) => { for (let i = 0; i < t.length; i++) v.setUint8(o + i, t.charCodeAt(i)); };
  w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  w(36, "data"); v.setUint32(40, n * 2, true);
  return URL.createObjectURL(new Blob([buf], { type: "audio/wav" }));
}
function setChip(text, cls) { $("chipTxt").textContent = text; $("chip").className = "chip " + (cls || ""); }
function setBtn(on) {
  $("btnTxt").textContent = on ? "PARAR" : "OUVIR";
  $("icoPlay").style.display = on ? "none" : "block";
  $("icoStop").style.display = on ? "block" : "none";
}

/* ---------- conexao com o PC: tenta de novo sozinha e diz o que esta acontecendo ---------- */
async function ping() {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), 3000);
  try { const r = await fetch("/ping?" + Date.now(), { cache: "no-store", signal: ac.signal }); clearTimeout(t); return r.ok; }
  catch (e) { clearTimeout(t); return false; }
}
function connect() {
  clearTimeout(connTimer);
  if (!listening) return;
  attempt++;
  if (sock) { const o = sock; sock = null; o.onopen = o.onclose = o.onerror = o.onmessage = null; try { o.close(); } catch (e) {} }
  let s;
  try { s = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws"); }
  catch (e) { retry(); return; }
  sock = s; s.binaryType = "arraybuffer";
  const guard = setTimeout(() => {          /* se travar, desiste desta tentativa em 4s e tenta outra */
    if (sock === s && s.readyState !== 1) { sock = null; try { s.close(); } catch (e) {} retry(); }
  }, 4000);
  s.onopen = () => {
    clearTimeout(guard); attempt = 0; wsOpen = true;
    $("retry").style.display = "none"; $("hint").textContent = "";
    setChip("Conectado ao PC", "on"); $("st").textContent = "Conectado";
  };
  s.onmessage = (e) => {
    if (typeof e.data === "string") { rate = JSON.parse(e.data).rate; nextTime = 0; return; }
    lastData = Date.now(); play(e.data);
  };
  s.onerror = () => {};
  s.onclose = () => {
    clearTimeout(guard);
    if (sock !== s) return;
    sock = null; wsOpen = false; playing = false; $("eq").className = "eq";
    retry();
  };
}
function retry() {
  if (!listening) return;
  setChip("Procurando o PC", "wait");
  $("st").textContent = "Procurando o PC... (tentativa " + attempt + ")";
  connTimer = setTimeout(connect, attempt <= 1 ? 0 : Math.min(3000, 500 + attempt * 400));
  if (attempt >= 3) { $("retry").style.display = "block"; diagnose(); }
}
async function diagnose() {
  const ok = await ping();
  if (!listening || wsOpen) return;
  $("hint").textContent = ok
    ? "PC encontrado. Reconectando o áudio..."
    : "Não consigo falar com o PC. Confira se o Audio Sound está aberto no PC e se o celular está no mesmo Wi-Fi.";
}
async function pcCheck() {
  if (listening) return;
  const ok = await ping();
  if (listening) return;
  setChip(ok ? "PC encontrado" : "Procurando o PC", ok ? "on" : "wait");
  $("st").textContent = ok ? "Pronto. Toque em OUVIR" : "Procurando o PC...";
}

/* ---------- audio: nao bloqueia a conexao ---------- */
async function initAudio() {
  try {
    const c = new AC(); ctx = c;
    const r = c.resume();
    try { keep = new Audio(silentWav()); keep.loop = true; keep.play().catch(() => {}); } catch (e) {}
    await wait(r, 1500);
    const u = c.createBufferSource(); u.buffer = c.createBuffer(1, 1, 22050); u.connect(c.destination); u.start(0);
    const g = c.createGain(); g.gain.value = $("vol").value / 100;
    let routed = false;
    try {            /* sai por um player de midia: continua tocando com a tela desligada */
      const d = c.createMediaStreamDestination(); g.connect(d);
      const a = new Audio(); a.srcObject = d.stream;
      await wait(a.play(), 1500);
      if (!a.paused) { out = a; routed = true; }
    } catch (e) {}
    if (!routed) { try { g.disconnect(); } catch (e) {} g.connect(c.destination); }
    if (!listening || ctx !== c) { try { c.close(); } catch (e) {} return; }
    gain = g;
    if ("mediaSession" in navigator) {
      try {
        navigator.mediaSession.metadata = new MediaMetadata({ title: "Som do PC", artist: "Audio Sound" });
        navigator.mediaSession.playbackState = "playing";
        navigator.mediaSession.setActionHandler("pause", () => stop());
        navigator.mediaSession.setActionHandler("stop", () => stop());
      } catch (e) {}
    }
  } catch (e) { $("hint").textContent = "Erro no áudio: " + (e && e.message ? e.message : e); }
}
async function keepAwake() {
  if (!$("awake").checked) return;
  try { wake = await navigator.wakeLock.request("screen"); } catch (e) {}
  try { await $("nosleep").play(); } catch (e) {}
}
function start() {
  listening = true; playing = false; wsOpen = false; nextTime = 0; lastData = 0; attempt = 0;
  setBtn(true); $("ring").classList.add("on");
  setChip("Conectando", "wait"); $("st").textContent = "Conectando ao PC..."; $("hint").textContent = "";
  connect();       /* a conexao comeca na hora, sem esperar o audio */
  initAudio();
  keepAwake();
}
function stop() {
  listening = false; playing = false; wsOpen = false; attempt = 0;
  clearTimeout(connTimer);
  if (sock) { const o = sock; sock = null; o.onopen = o.onclose = o.onerror = o.onmessage = null; try { o.close(); } catch (e) {} }
  if (ctx) { try { ctx.close(); } catch (e) {} ctx = null; gain = null; }
  if (keep) { try { keep.pause(); } catch (e) {} keep = null; }
  if (out) { try { out.pause(); } catch (e) {} out = null; }
  try { $("nosleep").pause(); } catch (e) {}
  if (wake) { try { wake.release(); } catch (e) {} wake = null; }
  if ("mediaSession" in navigator) { try { navigator.mediaSession.playbackState = "none"; } catch (e) {} }
  $("eq").className = "eq"; $("ring").classList.remove("on"); setBtn(false);
  $("retry").style.display = "none"; $("hint").textContent = "Toque em OUVIR para voltar.";
  pcCheck();
}
function play(buf) {
  const s = new Int16Array(buf), n = s.length >> 1;
  if (!n || !ctx || !gain) return;
  const ab = ctx.createBuffer(2, n, rate);
  const L = ab.getChannelData(0), R = ab.getChannelData(1);
  pkts++;
  for (let i = 0; i < n; i++) {
    const l = s[2 * i], r = s[2 * i + 1];
    L[i] = l / 32768; R[i] = r / 32768;
    const m = l < 0 ? -l : l; if (m > pk) pk = m;
  }
  const src = ctx.createBufferSource();
  src.buffer = ab; src.connect(gain);
  const now = ctx.currentTime;
  if (nextTime < now + 0.01) nextTime = now + lat;
  if (nextTime - now > 0.9) return;
  src.start(nextTime);
  nextTime += ab.duration;
}

/* ---------- reconecta na hora quando voce volta ao app ou a rede volta ---------- */
function reconnectNow() { if (listening && !wsOpen) { attempt = 0; connect(); } }
document.addEventListener("visibilitychange", () => {
  if (document.hidden || !listening) return;
  if (ctx && ctx.state === "suspended") ctx.resume();
  if (out && out.paused) out.play().catch(() => {});
  reconnectNow(); keepAwake();
});
addEventListener("online", reconnectNow);
addEventListener("pageshow", reconnectNow);
setInterval(() => {
  if (listening && out && out.paused) out.play().catch(() => {});
  if (listening && ctx) {
    if (ctx.state === "suspended") ctx.resume();
    $("dbg").textContent = "pacotes " + pkts + " · nível " + Math.round(pk / 327.68) + "% · áudio do celular: " + ctx.state;
    pk = 0;
  }
  if (!listening || !wsOpen) return;
  const live = Date.now() - lastData < 2500;
  if (live && !playing) { playing = true; $("eq").className = "eq on"; }
  if (!live && playing) { playing = false; $("eq").className = "eq"; }
  if (live) {
    $("st").textContent = "Tocando o som do PC";
    $("hint").textContent = "Se não ouvir, aumente o volume de mídia do celular.";
  } else {
    $("st").textContent = "Conectado, aguardando som do PC";
    $("hint").textContent = "Toque algo no PC. Se nada chegar, abra o app Audio Sound no PC e confira a fonte do áudio.";
  }
}, 1000);
setInterval(pcCheck, 4000); pcCheck();
</script></body></html>
"""


def to_stereo(raw, ch):
    if ch == 2:
        return raw
    a = np.frombuffer(raw, dtype=np.int16)
    if ch == 1:
        return np.repeat(a, 2).tobytes()
    a = a.reshape(-1, ch).astype(np.float32)
    if ch >= 6:
        left = a[:, 0] + 0.7 * a[:, 2] + 0.7 * a[:, 4]
        right = a[:, 1] + 0.7 * a[:, 2] + 0.7 * a[:, 5]
        if ch >= 8:
            left += 0.7 * a[:, 6]
            right += 0.7 * a[:, 7]
        st = np.stack([left, right], axis=1) * 0.6
    else:
        st = a[:, :2]
    return np.clip(st, -32768, 32767).astype(np.int16).tobytes()


def broadcast(item):
    for q in list(clients):
        if q.full():
            try:
                q.get_nowait()
            except Exception:
                pass
        try:
            q.put_nowait(item)
        except Exception:
            pass


async def index(request):
    global last_view
    last_view = (request.remote, time.time())
    return web.Response(text=PAGE.replace("Audio Sound 1.0", "Audio Sound " + VERSION), content_type="text/html")


ICONS = {"icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png"}


async def static_file(request):
    name = request.match_info["name"]
    path = os.path.join(ASSETS, name)
    if name not in ICONS or not os.path.exists(path):
        raise web.HTTPNotFound()
    return web.FileResponse(path)


async def manifest(request):
    return web.json_response({
        "name": "Audio Sound", "short_name": "Audio Sound", "start_url": "/", "display": "standalone",
        "background_color": "#05070D", "theme_color": "#05070D",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, content_type="application/manifest+json")


async def ping(request):
    return web.Response(text="ok", headers={"Cache-Control": "no-store"})


async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=8)
    await ws.prepare(request)
    q = asyncio.Queue(maxsize=40)
    clients[q] = request.remote or "?"
    await ws.send_json({"rate": RATE})

    async def sender():
        try:
            while True:
                item = await q.get()
                if isinstance(item, bytes):
                    await ws.send_bytes(item)
                else:
                    await ws.send_json(item)
        except Exception:
            pass

    task = asyncio.create_task(sender())
    try:
        async for _ in ws:
            pass
    finally:
        task.cancel()
        clients.pop(q, None)
    return ws


def quiet(lp, ctx):
    if isinstance(ctx.get("exception"), (ConnectionResetError, ConnectionAbortedError)):
        return
    lp.default_exception_handler(ctx)


def server_thread(ready):
    global SERVER_ERR

    async def go():
        global loop, SERVER_ERR
        loop = asyncio.get_running_loop()
        loop.set_exception_handler(quiet)
        app = web.Application()
        app.add_routes([web.get("/", index), web.get("/ws", ws_handler),
                        web.get("/ping", ping),
                        web.get("/manifest.webmanifest", manifest),
                        web.get(r"/{name:[\w.-]+\.png}", static_file)])
        runner = web.AppRunner(app)
        await runner.setup()
        err = None
        for _ in range(15):
            try:
                await web.TCPSite(runner, "0.0.0.0", PORT).start()
                err = None
                break
            except OSError as e:
                err = e
                await asyncio.sleep(1)
        if err:
            SERVER_ERR = f"Não consegui abrir a porta {PORT}. O Audio Sound já está aberto em outra janela? ({err})"
            ready.set()
            return
        ready.set()
        await asyncio.Event().wait()

    try:
        asyncio.run(go())
    except Exception as e:
        SERVER_ERR = str(e)
        ready.set()


def local_ips():
    ips = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ips.append(s.getsockname()[0])
    except Exception:
        pass
    finally:
        s.close()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips or ["127.0.0.1"]


def clean(name):
    return name.replace(" [Loopback]", "")


def list_devices(p):
    wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
    default_out = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
    devices = list(p.get_loopback_device_info_generator())
    if not devices:
        return [], None
    default = next((d for d in devices if default_out["name"] in d["name"]), devices[0])
    return devices, default


class Capture:
    """Captura o som do PC. Modo automatico: escuta todas as saidas e usa a que estiver tocando."""

    def __init__(self, p):
        self.p = p
        self.streams = []
        self.lock = threading.Lock()
        self.active = None
        self.active_seen = 0.0
        self.auto = True

    def stop(self):
        ss, self.streams = self.streams, []
        for s in ss:
            try:
                s.stop_stream()
                s.close()
            except Exception:
                pass
        self.active = None

    def _open(self, dev, auto):
        ch = int(dev["maxInputChannels"])
        rate = int(dev["defaultSampleRate"])
        idx = dev["index"]
        name = clean(dev["name"])

        def cb(in_data, frame_count, time_info, status):
            global level, RATE, active_name
            try:
                a = np.frombuffer(in_data, dtype=np.int16)
                peak = int(np.abs(a.astype(np.int32)).max()) if a.size else 0
                send = True
                if auto:
                    now = time.time()
                    with self.lock:
                        if self.active == idx:
                            if peak >= 3:
                                self.active_seen = now
                        elif peak >= 3 and (self.active is None or now - self.active_seen > 1.0):
                            self.active = idx
                            self.active_seen = now
                            active_name = name
                            if rate != RATE:
                                RATE = rate
                                loop.call_soon_threadsafe(broadcast, {"rate": rate})
                        else:
                            send = False
                if send:
                    level = max(level, peak / 32768.0)
                    loop.call_soon_threadsafe(broadcast, to_stereo(in_data, ch))
            except Exception:
                pass
            return (None, pyaudio.paContinue)

        stream = self.p.open(
            format=pyaudio.paInt16, channels=ch, rate=rate, input=True,
            input_device_index=idx, frames_per_buffer=CHUNK, stream_callback=cb,
        )
        self.streams.append(stream)
        return rate, name

    def start(self, devices, single=None):
        global RATE, active_name
        self.stop()
        if single is not None:
            self.auto = False
            rate, name = self._open(single, False)
            RATE = rate
            active_name = name
            loop.call_soon_threadsafe(broadcast, {"rate": rate})
            return
        self.auto = True
        active_name = ""
        errors = []
        for d in devices:
            try:
                self._open(d, True)
            except Exception as e:
                errors.append(str(e))
        if not self.streams:
            raise RuntimeError("Nenhum dispositivo pôde ser aberto. " + " ".join(errors[:1]))


# ---------------------------------------------------------------- atualizacao
def load_cfg():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(d):
    os.makedirs(DATA, exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(d, f)


def repo_base(repo):
    repo = repo.strip().strip("/")
    if repo.startswith("http"):
        return repo.rstrip("/")
    return f"https://raw.githubusercontent.com/{repo}/main"


def http_get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "AudioSound-Updater"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))) or (0,)


def check_update(repo):
    base = repo_base(repo)
    info = json.loads(http_get(f"{base}/version.json?t={int(time.time())}").decode("utf-8"))
    return base, info


def apply_update(base, info):
    """Baixa os arquivos novos, confere se o codigo esta valido, guarda uma copia antiga e troca."""
    tmp = tempfile.mkdtemp(prefix="audiosound_")
    staged = []
    try:
        for rel in info.get("files", []):
            rel_n = os.path.normpath(rel)
            if os.path.isabs(rel_n) or rel_n.startswith("..") or not rel_n.lower().endswith((".py", ".png", ".ico")):
                raise ValueError("Arquivo não permitido na atualização: " + str(rel))
            url = f"{base}/{urllib.parse.quote(rel.replace(chr(92), '/'))}?t={int(time.time())}"
            data = http_get(url, 30)
            if rel_n.lower().endswith(".py"):
                compile(data.decode("utf-8"), rel, "exec")
            dst = os.path.join(tmp, rel_n)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(data)
            staged.append(rel_n)
        if "audio_sound.py" not in staged:
            raise ValueError("A atualização não tem o arquivo principal.")
        backup = os.path.join(DATA, "backup", VERSION)
        for rel in staged:
            target = os.path.join(HERE, rel)
            if os.path.exists(target):
                bk = os.path.join(backup, rel)
                os.makedirs(os.path.dirname(bk), exist_ok=True)
                shutil.copy2(target, bk)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(tmp, rel), target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def restart_app():
    try:
        cmd = json.loads(os.environ.get("AUDIOSOUND_CMD", ""))
    except Exception:
        cmd = [sys.executable, os.path.join(HERE, "audio_sound.py")]
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
    subprocess.Popen(cmd, creationflags=flags, close_fds=True)
    os._exit(0)


def send_test_tone():
    """Envia um tom de teste direto ao celular (testa a rede, sem depender do som do PC)."""
    if loop is None:
        return

    def work():
        rate = RATE
        n = rate * 3 // 2
        t = np.arange(n) / rate
        env = np.minimum(1.0, np.minimum(t, t[-1] - t) * 20)
        mono = (np.sin(2 * np.pi * 660 * t) * env * 0.35 * 32767).astype(np.int16)
        st = np.repeat(mono, 2)
        step = CHUNK * 2
        for i in range(0, len(st), step):
            loop.call_soon_threadsafe(broadcast, st[i:i + step].tobytes())
            time.sleep(CHUNK / rate)

    threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------- janela
BG, CARD, BORDER = "#05070D", "#0C111C", "#1A2338"
BLUE, BLUE_D = "#1F66F0", "#1A58D6"
TXT, MUTED = "#E8EEFF", "#8A97B5"
GRAY, OK, WAIT = "#4A5778", "#22C55E", "#2F7BFF"


def run_gui(p, cap, devices, default):
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk

    root = tk.Tk()
    root.title(APP_NAME)
    try:
        root.iconbitmap(os.path.join(ASSETS, "icon.ico"))
    except Exception:
        pass
    root.configure(bg=BG)
    root.geometry("440x700")
    root.resizable(False, False)

    st = ttk.Style()
    st.theme_use("clam")
    st.configure("TCombobox", fieldbackground=CARD, background=BORDER, foreground=TXT,
                 arrowcolor=TXT, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=6)
    st.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TXT)],
           selectbackground=[("readonly", CARD)], selectforeground=[("readonly", TXT)])
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TXT)
    root.option_add("*TCombobox*Listbox.selectBackground", BLUE)
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

    # cabecalho
    head = tk.Frame(root, bg=BG)
    head.pack(fill="x", padx=24, pady=(20, 8))
    logo = tk.Canvas(head, width=44, height=44, bg=BG, highlightthickness=0)
    logo.pack(side="left")
    logo.create_rectangle(0, 0, 44, 44, fill=BLUE, outline="")
    for x, h in ((10, 10), (17, 22), (24, 15), (31, 26)):
        logo.create_rectangle(x, 22 - h / 2, x + 4, 22 + h / 2, fill="#FFFFFF", outline="")
    tb = tk.Frame(head, bg=BG)
    tb.pack(side="left", padx=12)
    tk.Label(tb, text=APP_NAME, font=("Segoe UI Semibold", 18), bg=BG, fg=TXT).pack(anchor="w")
    tk.Label(tb, text=f"Som do PC no seu celular · v{VERSION}", font=("Segoe UI", 10), bg=BG, fg=MUTED).pack(anchor="w")
    btn_upd = tk.Button(head, text="Atualizações", font=("Segoe UI", 9, "bold"), bg=CARD, fg=TXT,
                        activebackground=BORDER, activeforeground=TXT, relief="flat", padx=10, pady=4,
                        cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
    btn_upd.pack(side="right")

    # status
    card = tk.Frame(root, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
    card.pack(fill="x", padx=24, pady=8)
    card.columnconfigure(1, weight=1)
    dot = tk.Canvas(card, width=22, height=22, bg=CARD, highlightthickness=0)
    dot.grid(row=0, column=0, rowspan=2, padx=16, pady=14)
    dot_id = dot.create_oval(4, 4, 18, 18, fill=GRAY, outline="")
    status = tk.Label(card, text="", font=("Segoe UI Semibold", 13), bg=CARD, fg=TXT, anchor="w")
    status.grid(row=0, column=1, sticky="w", pady=(12, 0))
    sub = tk.Label(card, text="", font=("Segoe UI", 9), bg=CARD, fg=MUTED, anchor="w")
    sub.grid(row=1, column=1, sticky="w", pady=(0, 12))

    # QR
    qrbox = tk.Frame(root, bg="#FFFFFF", padx=8, pady=8)
    qrbox.pack(pady=(8, 6))
    qr = tk.Canvas(qrbox, width=130, height=130, bg="#FFFFFF", highlightthickness=0)
    qr.pack()
    arow = tk.Frame(root, bg=BG)
    arow.pack(pady=(2, 8))
    addr = tk.Label(arow, text="", font=("Consolas", 12, "bold"), bg=BG, fg=TXT)
    addr.pack(side="left", padx=(0, 10))
    copy_btn = tk.Button(arow, text="Copiar", font=("Segoe UI", 9, "bold"), bg=CARD, fg=TXT,
                         activebackground=BORDER, activeforeground=TXT, relief="flat", padx=10,
                         highlightthickness=1, highlightbackground=BORDER, cursor="hand2")
    copy_btn.pack(side="left")

    def row(text, values, current, handler):
        f = tk.Frame(root, bg=BG)
        f.pack(fill="x", padx=24, pady=4)
        tk.Label(f, text=text, width=14, anchor="w", font=("Segoe UI", 9, "bold"), bg=BG, fg=MUTED).pack(side="left")
        cb = ttk.Combobox(f, values=values, state="readonly", font=("Segoe UI", 10))
        cb.current(current)
        cb.pack(side="left", fill="x", expand=True)
        cb.bind("<<ComboboxSelected>>", lambda e: handler(cb.current()))
        return cb

    ips = local_ips()
    url = {"v": ""}

    def draw_qr(ip):
        import qrcode
        url["v"] = f"http://{ip}:{PORT}"
        addr.config(text=url["v"])
        q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(url["v"])
        q.make(fit=True)
        m = q.get_matrix()
        c = 130 / len(m)
        qr.delete("all")
        for y, r in enumerate(m):
            for x, v in enumerate(r):
                if v:
                    qr.create_rectangle(x * c, y * c, (x + 1) * c + 0.6, (y + 1) * c + 0.6, fill="#05070D", outline="#05070D")

    def pick_ip(i):
        draw_qr(ips[i])

    def pick_dev(i):
        try:
            if i == 0:
                cap.start(devices)
            else:
                cap.start(devices, single=devices[i - 1])
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Não consegui usar essa fonte de áudio.\n{e}")

    names = ["Automática (recomendado)"] + [clean(d["name"]) for d in devices]
    row("Fonte do áudio", names, 0, pick_dev)
    row("Endereço do PC", ips, 0, pick_ip)
    draw_qr(ips[0])
    pick_dev(0)

    # medidor
    mh = tk.Frame(root, bg=BG)
    mh.pack(fill="x", padx=24, pady=(12, 4))
    tk.Label(mh, text="Nível do som do PC", font=("Segoe UI", 9, "bold"), bg=BG, fg=MUTED).pack(side="left")
    src = tk.Label(mh, text="", font=("Segoe UI", 9), bg=BG, fg=MUTED)
    src.pack(side="right")
    meter = tk.Canvas(root, width=392, height=10, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
    meter.pack()
    bar = meter.create_rectangle(0, 0, 0, 10, fill=BLUE, outline="")

    def copy():
        root.clipboard_clear()
        root.clipboard_append(url["v"])
        copy_btn.config(text="Copiado")
        root.after(1500, lambda: copy_btn.config(text="Copiar"))
    copy_btn.config(command=copy)

    hint = tk.Label(root, text="", font=("Segoe UI", 9), bg=BG, fg=MUTED, wraplength=392, justify="left")

    def firewall():
        cmd = ("Start-Process netsh -Verb RunAs -WindowStyle Hidden -ArgumentList "
               f"'advfirewall firewall add rule name=AudioSound dir=in action=allow protocol=TCP localport={PORT} profile=any'")
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd])
            hint.config(text="Se o Windows perguntou, clique em Sim. Depois tente abrir no celular de novo.")
        except Exception as e:
            hint.config(text=f"Não consegui liberar o firewall: {e}")

    def tone():
        send_test_tone()
        hint.config(text="Tom de teste enviado. Se o celular tocar o bip, a conexão está perfeita.")

    def button(parent, text, cmd, primary):
        return tk.Button(parent, text=text, command=cmd, font=("Segoe UI Semibold", 10),
                         bg=BLUE if primary else CARD, fg="#FFFFFF" if primary else TXT,
                         activebackground=BLUE_D if primary else BORDER, activeforeground="#FFFFFF",
                         relief="flat", pady=9, cursor="hand2",
                         highlightthickness=0 if primary else 1, highlightbackground=BORDER)

    brow = tk.Frame(root, bg=BG)
    brow.pack(fill="x", padx=24, pady=(16, 6))
    brow.columnconfigure(0, weight=1)
    brow.columnconfigure(1, weight=1)
    button(brow, "Testar no celular", tone, True).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    button(brow, "Liberar firewall", firewall, False).grid(row=0, column=1, sticky="ew", padx=(6, 0))
    hint.config(text="Sem conexão? Clique em Liberar firewall e confira se o celular está no mesmo Wi-Fi do PC (sem dados móveis).")
    hint.pack(padx=24, anchor="w")

    # ---- atualizacoes dentro do app
    def ui(fn):
        root.after(0, fn)

    def check(manual):
        cfg = load_cfg()
        repo = cfg.get("repo", "")
        if not repo:
            if not manual:
                return
            repo = simpledialog.askstring(
                APP_NAME, "Cole aqui o endereço de atualização.\nExemplo: seuusuario/audio-sound", parent=root) or ""
            if not repo.strip():
                return
            cfg["repo"] = repo.strip()
            save_cfg(cfg)
        btn_upd.config(text="Verificando...", state="disabled")

        def work():
            try:
                base, info = check_update(repo)
                ui(lambda: found(base, info, manual))
            except Exception as e:
                err = e
                ui(lambda err=err: failed(err, manual))
        threading.Thread(target=work, daemon=True).start()

    def failed(err, manual):
        btn_upd.config(text="Atualizações", state="normal")
        if manual and messagebox.askyesno(
                APP_NAME, f"Não consegui verificar as atualizações.\n{err}\n\nConfira a internet e o endereço. Quer digitar outro endereço?"):
            cfg = load_cfg()
            cfg["repo"] = ""
            save_cfg(cfg)
            check(True)

    def found(base, info, manual):
        newer = vtuple(info.get("version", "0")) > vtuple(VERSION)
        if not newer:
            btn_upd.config(text="Atualizações", state="normal", bg=CARD)
            if manual:
                messagebox.showinfo(APP_NAME, f"Você já está na versão mais recente (v{VERSION}).")
            return
        btn_upd.config(text=f"Nova versão {info.get('version')}", state="normal", bg=BLUE, fg="#FFFFFF")
        if not manual:
            return
        notes = info.get("notes", "")
        if messagebox.askyesno(APP_NAME, f"Nova versão {info.get('version')} disponível.\n\n{notes}\n\nAtualizar agora?"):
            btn_upd.config(text="Atualizando...", state="disabled")

            def work():
                try:
                    apply_update(base, info)
                    ui(done)
                except Exception as e:
                    err = e
                    ui(lambda err=err: bad(err))
            threading.Thread(target=work, daemon=True).start()

    def bad(err):
        btn_upd.config(text="Atualizações", state="normal")
        messagebox.showerror(APP_NAME, f"A atualização não foi aplicada. Nada foi alterado.\n{err}")

    def done():
        messagebox.showinfo(APP_NAME, "Atualizado! O Audio Sound vai reiniciar agora.")
        cap.stop()
        restart_app()

    btn_upd.config(command=lambda: check(True))
    root.after(4000, lambda: check(False))

    shown = {"v": 0.0}

    def tick():
        global level
        shown["v"] = max(level, shown["v"] * 0.8)
        level = 0.0
        meter.coords(bar, 0, 0, min(1.0, shown["v"] * 1.6) * 392, 10)
        src.config(text=active_name if active_name else ("aguardando som..." if cap.auto else ""))
        phones = list(clients.values())
        ip, when = last_view
        if phones:
            dot.itemconfig(dot_id, fill=OK)
            status.config(text="Celular conectado")
            sub.config(text=f"{len(phones)} dispositivo(s): " + ", ".join(phones))
        elif ip and time.time() - when < 60:
            dot.itemconfig(dot_id, fill=WAIT)
            status.config(text="Celular abriu a página")
            sub.config(text=f"{ip} · toque em OUVIR no celular")
        else:
            dot.itemconfig(dot_id, fill=GRAY)
            status.config(text="Aguardando o celular")
            sub.config(text="Escaneie o QR code ou digite o endereço")
        root.after(150, tick)

    def close():
        cap.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    tick()
    root.mainloop()


def fatal(msg):
    print(msg)
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(APP_NAME, msg)
        r.destroy()
    except Exception:
        pass


def main():
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("blenzin.AudioSound")
    except Exception:
        pass
    try:
        p = pyaudio.PyAudio()
        devices, default = list_devices(p)
    except Exception as e:
        fatal(f"Não consegui acessar o áudio do Windows.\n{e}")
        return
    if not devices:
        fatal("Nenhum dispositivo de áudio encontrado.")
        return
    ready = threading.Event()
    threading.Thread(target=server_thread, args=(ready,), daemon=True).start()
    ready.wait(25)
    if SERVER_ERR:
        fatal(SERVER_ERR)
        return
    cap = Capture(p)
    try:
        import tkinter  # noqa: F401
    except ImportError:
        cap.start(devices)
        print(f"{APP_NAME} (sem janela). Abra no celular: http://{local_ips()[0]}:{PORT}")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        return
    try:
        run_gui(p, cap, devices, default)
    except Exception:
        import traceback
        fatal("Erro inesperado:\n" + traceback.format_exc())
    finally:
        cap.stop()
        p.terminate()


if __name__ == "__main__":
    main()
