"use strict";

const $ = id => document.getElementById(id);
const demo = {source: "demo", wallet_address: "0x7a3f92d13519ea28b670ca272278d242be528f31"};
const state = {page: 0, descending: true, signal: null, configured: false};
const size = 8;
const paths = {
  external: "M6 18 18 6M7 6h11v11",
  spark: "m10 3 2.4 7L19 12l-6.6 2L10 21l-2.4-7L1 12l6.6-2L10 3Zm10-2v6m-3-3h6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  search: "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5",
  copy: "M9 9h11v12H9zM5 15H3V3h12v2",
  calendar: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18",
  filter: "M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zm6 10h4v4h-4z",
  pulse: "M2 12h5l3-9 4 18 3-9h5",
  large: "M5 17 17 5M6 5h11v11M5 21h16",
  info: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.2",
  down: "M12 4v16m-6-6 6 6 6-6",
  up: "M12 20V4m-6 6 6-6 6 6",
  incoming: "M19 5 5 19M5 8v11h11",
  outgoing: "M5 19 19 5M8 5h11v11",
  chevron: "m6 9 6 6 6-6",
  left: "m15 6-6 6 6 6",
  right: "m9 6 6 6-6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  x: "M6 6l12 12M6 18 18 6",
  github: "M9 22v-4c-4 1-4-2-6-2m12 6v-4a4 4 0 0 0-1-3c3-.4 6-1.6 6-6 0-1.3-.5-2.5-1.4-3.4.4-1.1.3-2.3-.1-3.5-1.8 0-3.1.9-4.2 1.5a13 13 0 0 0-5 0C8 2.8 7 2.1 5 2c-.4 1.2-.5 2.4-.1 3.6C4 6.6 3.6 7.8 3.6 9c0 4.4 3 5.6 6 6A4 4 0 0 0 9 18",
};

function el(tag, cls = "", text = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}
function svg(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
  return node;
}
function icon(name) {
  const node = svg("svg", {class:"icon", viewBox:"0 0 24 24", "aria-hidden":true, fill:"none",
    stroke:"currentColor", "stroke-width":1.8, "stroke-linecap":"round", "stroke-linejoin":"round"});
  node.append(svg("path", {d:paths[name]}));
  return node;
}
document.querySelectorAll("[data-icon]").forEach(node => node.replaceWith(icon(node.dataset.icon)));

function coin(token) {
  const node = svg("svg", {viewBox:"0 0 24 24", class:"coin", "aria-hidden":true});
  const eth = token === "ETH";
  node.append(svg("circle",{cx:12,cy:12,r:12,fill:eth?"#667de4":token==="USDC"?"#2775ca":"#427d79"}));
  if (eth) {
    node.append(svg("path",{d:"M12 2 6 12l6 3.5 6-3.5ZM6 13.5l6 8 6-8-6 3.7Z",fill:"white"}),
                svg("path",{d:"M12 2v13.5l6-3.5Zm0 15.2v4.3l6-8Z",fill:"#b7c5ff"}));
  } else {
    const text = svg("text", {x:12,y:17,fill:"white","font-size":15,"text-anchor":"middle"});
    text.textContent = token === "USDC" ? "$" : token[0];
    node.append(text);
  }
  return node;
}

const short = s => s.length > 16 ? s.slice(0,6)+"…"+s.slice(-4) : s;
const dateText = (date, year=false) => new Date(date).toLocaleDateString("en-US",
  {month:"short", day:"numeric", year: year ? "numeric":undefined, timeZone:"UTC"});
const number = n => Number(n).toLocaleString("en-US", Math.abs(n) > 1e7 || (n != 0 && Math.abs(n) < 0.0001)
  ? {notation:"scientific",maximumFractionDigits:3}
  : {maximumFractionDigits:4});
let toastTimer;
async function copy(address) {
  try {
    await navigator.clipboard.writeText(address);
    $("toast").textContent = "Address copied";
  } catch {
    $("toast").textContent = address;
  }
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").hidden = true, 2400);
}

async function post(path, data) {
  const res = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(data)});
  if (!res.headers.get("content-type")?.includes("application/json")) throw Error("Server unavailable.");
  const body = await res.json();
  if (!res.ok) {
    const error = Array.isArray(body.detail) ? body.detail[0].msg : body.detail;
    throw Error(error || "Analysis failed.");
  }
  return body;
}
async function analyze(input) {
  const report = await post("/analyze-wallet", input);
  state.report = report;
  state.input = input;
  state.descending = true;
  state.rows = report.transactions.map((tx, i) => {
    const sent = tx.from_address === report.wallet_address;
    return {...tx, id:i+1, direction:sent?"Sent":"Received", peer:sent?tx.to_address:tx.from_address};
  });
  state.matches = new Map();
  for (const signal of report.signals) {
    for (const id of signal.tx_ids) {
      if (!state.matches.has(id)) state.matches.set(id, []);
      state.matches.get(id).push(signal);
    }
  }
  $("agentBtn").disabled = $("export").disabled = false;
  $("loading").hidden = $("alert").hidden = true;
  $("source").hidden = false;
  $("source").textContent = {demo:"Demo data", custom:"Imported", ethereum:"Ethereum · Sample"}[report.provenance.source];
  $("wallet").replaceChildren(short(report.wallet_address), icon("copy"));
  $("wallet").title = report.wallet_address;
  $("dateRange").hidden = !state.rows.length;
  if (state.rows.length) {
    const first = state.rows[0].timestamp, last = state.rows.at(-1).timestamp;
    $("dateRange").replaceChildren(icon("calendar"), first.slice(0,10)===last.slice(0,10) ? dateText(last,true)
      : dateText(first, first.slice(0,4)!==last.slice(0,4))+" – "+dateText(last,true));
  }
  const f = report.extracted_features;
  $("scope").textContent = report.provenance.scope+" "+report.provenance.rows_excluded+" excluded.";
  $("scopeNote").textContent = $("scope").textContent;
  $("snapshot").textContent = "Snapshot "+report.provenance.snapshot_id.slice(0,10);
  $("snapshot").title = report.provenance.snapshot_id;
  $("asset").replaceChildren(...f.by_asset.map(flow => new Option(flow.token, flow.token)));
  $("asset").parentNode.hidden = !f.by_asset.length;
  $("answer").replaceChildren();
  $("dashboard").hidden = false;
  drawFlows();
  renderSignals();
  filterSignal(null);
}

function drawFlows() {
  const token = $("asset").value;
  const flow = state.report.extracted_features.by_asset.find(item => item.token === token);
  $("assetIcon").replaceChildren(coin(token || "—"));
  for (const [id,key] of [["inflow","incoming"],["outflow","outgoing"],["net","net"]]) {
    const value = flow?.[key];
    const sign = id === "net" && Number(value)>0 ? "+" : "";
    $(id).replaceChildren(flow ? sign+number(value)+" " : "—",el("small","",token));
    $(id).title = flow ? value+" "+token : "";
  }
  $("net").className = Number(flow?.net)>0 ? "positive" : Number(flow?.net)<0 ? "negative" : "";
  drawChart();
}

function drawChart() {
  const chart = $("chart"), {width:w, height:h} = chart.getBoundingClientRect();
  chart.replaceChildren();
  $("tip").hidden = true;
  if (!state.rows?.length || !w) {
    const empty = svg("text",{x:"50%",y:"50%","text-anchor":"middle"});
    empty.textContent = "No qualifying transfers";
    chart.append(empty);
    return;
  }
  const first = Date.parse(state.rows[0].timestamp.slice(0,10));
  const last = Date.parse(state.rows.at(-1).timestamp.slice(0,10));
  const hours = first === last;
  const step = hours ? 3600000 : 86400000 * Math.ceil(((last-first)/86400000 + 1) / 32);
  const bins = Array.from({length: hours ? 24 : Math.floor((last-first)/step)+1}, () => [0,0]);
  for (const row of state.rows) {
    if (row.token === $("asset").value) {
      bins[Math.floor((Date.parse(row.timestamp)-first)/step)][row.direction === "Sent" ? 1 : 0] += Number(row.amount);
    }
  }
  const max = Math.max(...bins.flat());
  const unit = max ? 10**Math.floor(Math.log10(max/4)) : 1;
  const peak = Math.ceil(max / (unit*4) || 1)*unit*4;
  const left = peak>1e4 || peak<0.01 ? 60:34, right=w-16, bottom=h-28;
  const x = i => left+(right-left)*i/(bins.length-1);
  const y = n => bottom-(bottom-10)*n/peak;
  const label = i => hours ? String(i).padStart(2,"0")+":00" : dateText(first+i*step);
  chart.setAttribute("aria-label", "Inflow and outflow in "+$("asset").value+" per "+(hours?"hour":step/86400000+" day(s)")+" UTC");
  for (let i=0;i<=4;i++) {
    const value = peak*i/4;
    const text = svg("text",{x:left-10,y:y(value)+4,"text-anchor":"end"});
    text.textContent = number(value);
    chart.append(svg("line",{x1:left,x2:right,y1:y(value),y2:y(value),stroke:"#2b3440","stroke-dasharray":i?"3 4":"0"}),text);
  }
  const ticks = Math.min(bins.length-1,w<460?3:6);
  for (let i=0;i<=ticks;i++) {
    const j = Math.round((bins.length-1)*i/ticks);
    const text = svg("text",{x:x(j),y:h-4,"text-anchor":i===ticks?"end":i===0?"start":"middle"});
    text.textContent = label(j);
    chart.append(text);
  }
  const colors = ["#58dec0","#aa93ff"];
  colors.forEach((color,k) => {
    const gradient = svg("linearGradient",{id:"fill"+k,x1:0,x2:0,y1:0,y2:1});
    gradient.append(svg("stop",{offset:"0%", "stop-color":color,"stop-opacity":0.30}),
                    svg("stop",{offset:"100%", "stop-color":color,"stop-opacity":0.015}));
    const points = bins.map((b,i) => [x(i), y(b[k])]);
    let d = "M"+points[0].join(" ");
    points.slice(1).forEach(([px,py],i) => {
      const [prevX,prevY] = points[i], bend=(px-prevX)*0.36;
      d += ` C${prevX+bend} ${prevY} ${px-bend} ${py} ${px} ${py}`;
    });
    chart.append(gradient,svg("path",{d:d+` L${right} ${bottom} L${left} ${bottom} Z`,fill:`url(#fill${k})`}),
      svg("path",{d,stroke:color,"stroke-width":2.4,fill:"none","stroke-linejoin":"round"}));
  });
  const hover = svg("g",{visibility:"hidden"});
  chart.append(hover);
  chart.onpointermove = e => {
    const pos = e.clientX-chart.getBoundingClientRect().left;
    const i = Math.max(0, Math.min(bins.length-1, Math.round((pos-left)/(right-left)*(bins.length-1))));
    hover.replaceChildren(svg("line",{x1:x(i),x2:x(i),y1:8,y2:bottom,stroke:"#96a6bb","stroke-dasharray":"3 4"}),
      ...colors.map((color,k)=>svg("circle",{cx:x(i),cy:y(bins[i][k]),r:4,fill:color,stroke:"#121820","stroke-width":2})));
    hover.setAttribute("visibility","visible");
    const tip = $("tip");
    const end = step>86400000 ? " – "+dateText(Math.min(last,first+(i+1)*step-86400000)):"";
    tip.textContent = `${label(i)}${end} UTC\nInflow   ${number(bins[i][0])}\nOutflow   ${number(bins[i][1])}`;
    tip.hidden = false;
    tip.style.left = Math.max(0,Math.min(w-tip.offsetWidth,x(i)>w*0.58 ? x(i)-tip.offsetWidth-12:x(i)+12))+"px";
  };
  chart.onpointerleave = () => {
    hover.setAttribute("visibility","hidden");
    $("tip").hidden = true;
  };
}
new ResizeObserver(drawChart).observe($("plot"));
$("asset").onchange = drawFlows;
$("wallet").onclick = () => copy(state.report.wallet_address);

function renderSignals() {
  const {ai_analysis: review, signals} = state.report;
  const level = review.risk_level;
  $("priority").className = "badge "+level;
  $("priority").textContent = level==="insufficient_data" ? "No data" : level[0].toUpperCase()+level.slice(1)+" priority";
  $("signals").replaceChildren();
  if (!signals.length) {
    $("signals").append(el("p","",review.wallet_summary+" "+review.suggested_followup[0]));
  }
  for (const signal of signals) {
    const item = el("div","signal "+signal.rule);
    const content = el("div");
    const n = signal.tx_ids.length;
    const btn = el("button","plain",`View ${n} transfer${n===1?"":"s"}`);
    btn.append(icon("arrow"));
    btn.onclick = () => {
      filterSignal(signal);
      $("ledger").scrollIntoView({behavior:"smooth"});
    };
    content.append(el("h3","",signal.title),el("p","",signal.detail),btn);
    item.append(icon(signal.rule==="frequency"?"pulse":"large"),content);
    $("signals").append(item);
  }
}

function filterSignal(signal) {
  state.signal = signal;
  $("filter").value="";
  $("direction").value="all";
  $("activeFilter").hidden = !signal;
  if (signal) $("activeFilter").replaceChildren(signal.title, icon("x"));
  renderLedger();
}
function renderLedger(page=0) {
  const direction = $("direction").value;
  const q = $("filter").value.trim().toLowerCase();
  const allowed = state.signal && new Set(state.signal.tx_ids);
  const rows = state.rows.filter(tx => (!allowed || allowed.has(tx.id)) &&
    (direction==="all" || direction===tx.direction) && tx.peer.includes(q));
  if (state.descending) rows.reverse();
  $("sort").replaceChildren("Date & time (UTC)", icon(state.descending ? "down" : "up"));
  state.page = page;
  $("rows").replaceChildren();
  $("count").textContent = rows.length;
  $("empty").hidden = !!rows.length;
  for (const row of rows.slice(page*size, (page+1)*size)) {
    const tr = el("tr"), sent = row.direction==="Sent";
    function cell(...nodes) {
      const td = el("td");
      td.append(...nodes);
      tr.append(td);
      return td;
    }
    const time = el("time","",row.timestamp.slice(11,19));
    const date = cell(dateText(row.timestamp, state.rows[0].timestamp.slice(0,4)!==state.rows.at(-1).timestamp.slice(0,4)), time);
    date.title = "Row "+row.id+" · "+row.timestamp;
    const dir = el("span","direction flex "+(sent?"negative":"positive"));
    dir.append(icon(sent?"outgoing":"incoming"),row.direction);
    cell(dir);
    const peer = el("button","plain",short(row.peer));
    peer.title = "Copy "+row.peer;
    peer.append(icon("copy"));
    peer.onclick = () => copy(row.peer);
    cell(peer);
    const token = el("span","flex");
    token.append(coin(row.token),row.token);
    cell(token);
    const amount = cell((sent?"−":"+")+number(row.amount));
    amount.className = "number";
    amount.title = row.amount+" "+row.token;
    const tags = el("div","flex");
    for (const signal of state.matches.get(row.id) || []) {
      tags.append(el("span","badge",signal.title));
    }
    if (!tags.childElementCount) tags.append(el("span","dash","—"));
    if (row.tx_hash && state.report.provenance.source === "ethereum") {
      const link = el("a");
      link.href = "https://eth.blockscout.com/tx/"+row.tx_hash;
      link.target="_blank";
      link.rel="noopener noreferrer";
      link.setAttribute("aria-label","Open transaction on Blockscout");
      link.append(icon("external"));
      tags.append(link);
    }
    cell(tags).className = tags.childElementCount === 1 && tags.querySelector(".dash") ? "no-tags" : "";
    $("rows").append(tr);
  }
  $("pageLabel").textContent = rows.length ? `${page*size+1}–${Math.min(rows.length,(page+1)*size)} of ${rows.length} transfers` : "0 transfers";
  $("prev").disabled = page===0;
  $("next").disabled = (page+1)*size>=rows.length;
}
$("filter").oninput = $("direction").onchange = () => renderLedger();
$("activeFilter").onclick = () => filterSignal(null);
$("next").onclick = () => renderLedger(state.page+1);
$("prev").onclick = () => renderLedger(state.page-1);
$("sort").onclick = () => { state.descending = !state.descending; renderLedger(); };
$("export").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(state.report,null,2)],{type:"application/json"}));
  const link = el("a");
  link.download = "tracewell-"+state.report.provenance.snapshot_id.slice(0,10)+".json";
  link.href = url;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

document.querySelectorAll(".close").forEach(btn => btn.onclick = () => btn.closest("dialog").close());
$("method").onclick = $("priority").onclick = () => $("rulesDialog").showModal();

const mode = () => $("analyzeForm").elements.mode.value;
function setMode() {
  $("inputError").textContent = "";
  $("modeNote").textContent = {
    ethereum:"Read the latest page of external ETH transactions from Blockscout. Only enter a public address.",
    custom:"Paste a request with mock_transactions. Use quoted amounts for exact decimals.",
    demo:"Explore a synthetic four-week sample with ETH and USDC transfers. No network request to the chain."
  }[mode()];
  $("addressLabel").hidden = mode()!=="ethereum";
  $("example").hidden = mode()!=="ethereum";
  $("address").required = mode()==="ethereum";
  $("customLabel").hidden = mode()!=="custom";
}
$("example").onclick = () => {
  $("address").value = "0xd8da6bf26964af9d7eed9e03e53415d37aa96045";
};
$("custom").value = JSON.stringify({wallet_address:"0xabc",mock_transactions:[
  {timestamp:"2026-04-01T09:00:00Z",from_address:"0xdef",to_address:"0xabc",amount:"2.45",token:"ETH"}
]},null,2);
$("new").onclick = () => {
  setMode();
  $("analyzeDialog").showModal();
};
$("analyzeForm").elements.mode.forEach(radio => radio.onchange = setMode);
$("analyzeForm").onsubmit = async e => {
  e.preventDefault();
  $("inputError").textContent = "";
  $("submit").disabled = true;
  $("submit").textContent = "Analyzing…";
  try {
    let input;
    if (mode()==="custom") {
      const {wallet_address,mock_transactions} = JSON.parse($("custom").value);
      input = {source:"custom", wallet_address, mock_transactions};
    } else {
      input = mode()==="demo" ? demo : {source:"ethereum",wallet_address:$("address").value.trim()};
    }
    await analyze(input);
    $("analyzeDialog").close();
  } catch (error) {
    $("inputError").textContent = error.message;
  } finally {
    $("submit").disabled = false;
    $("submit").replaceChildren(icon("search"),"Run analysis");
  }
};

$("agentBtn").onclick = () => {
  $("agentDialog").showModal();
  $("askForm").hidden = !state.configured;
  $("agentNote").textContent = state.configured ?
    "Your question and selected evidence will be sent to the configured model. Check the cited records before relying on its answer." :
    "Local preview · The agent is offline. Set OPENAI_API_KEY on the server and restart to enable questions. Here is the current rules report.";
  if (!state.configured) {
    const review = state.report.ai_analysis;
    $("answer").replaceChildren(el("h3","","Rule summary"),el("p","",review.wallet_summary),
      el("h3","","Suggested checks"), ...review.suggested_followup.map(t => el("p","",t)));
  }
};
$("askForm").onsubmit = async e => {
  e.preventDefault();
  const report = state.report;
  $("ask").disabled = true;
  $("answer").textContent = "Checking the report…";
  try {
    const result = await post("/agent/analyze-wallet", {...state.input,question:$("question").value,
      expected_snapshot_id:report.provenance.snapshot_id});
    if (report !== state.report) return;
    $("answer").replaceChildren(result.agent_answer,
      ...result.citations.map(c => el("p","",`[${c.id}] ${c.evidence}`)),
      el("p","",result.tool_trace.map(t => t.tool).join(" → ")+` · ${result.usage.requests} model calls`));
  } catch (error) {
    if (report === state.report) $("answer").textContent = error.message;
  } finally {
    $("ask").disabled=false;
  }
};

fetch("/health").then(res=>res.json()).then(data=>{
  state.configured = data.agent_configured;
  $("status").textContent="API online";
  $("status").className="online";
}).catch(()=> $("status").textContent="API unavailable");

analyze(demo).catch(error=>{
  $("alert").hidden = false;
  $("loading").hidden = true;
  $("alert").textContent = error.message;
});
