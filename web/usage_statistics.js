"use strict";

let _usageRange = "latest";
let _usageData = null;
let _usageRequestSeq = 0;
let _usageRefreshTimer = null;
let _usageLoading = false;
let _usageFlowObserver = null;

function _usageLocale() {
    return typeof uiLocale === "function" ? uiLocale() : "zh-CN";
}

function _usageText(value) {
    return typeof t === "function" ? t(String(value || "")) : String(value || "");
}

function _usageEscape(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function(ch) {
        return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch];
    });
}

function _usageCount(value) {
    const number = Number(value || 0);
    return (Number.isFinite(number) ? Math.round(number) : 0).toLocaleString(_usageLocale());
}

function _usageCompactCount(value) {
    const number = Number(value || 0);
    if (!Number.isFinite(number)) return "0";
    if (Math.abs(number) >= 1000000000) return (number / 1000000000).toFixed(2) + "B";
    if (Math.abs(number) >= 1000000) return (number / 1000000).toFixed(2) + "M";
    if (Math.abs(number) >= 1000) return (number / 1000).toFixed(1) + "K";
    return _usageCount(number);
}

function _usageCost(value) {
    const number = Number(value || 0);
    return "¥" + (Number.isFinite(number) ? number.toFixed(2) : "0.00");
}

function _usageAnimateNumber(elementId, value, formatter) {
    const element = document.getElementById(elementId);
    if (!element) return;
    const target = Number(value || 0);
    if (!Number.isFinite(target) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        element.textContent = formatter(target || 0);
        return;
    }
    const sequence = String(Number(element.dataset.animationSequence || 0) + 1);
    element.dataset.animationSequence = sequence;
    const startAt = performance.now();
    const duration = 460;
    function frame(now) {
        if (element.dataset.animationSequence !== sequence) return;
        const progress = Math.min(1, (now - startAt) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        element.textContent = formatter(target * eased);
        if (progress < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
}

// A single travel clock carries both continuously connected flow prefixes.
let _usageWind = null, _usageWindFrame = 0, _usageWindStart = null;
const _usageWindDuration = USAGE_WIND_FLOW.duration;
function _usageWindPaint(t) {
    if(!_usageWind)return;
    const {tracks}= _usageWind;
    const distance=USAGE_WIND_FLOW.distanceAt(tracks,t);
    _usageWind.revealedDistance=distance;
    _usageWind.complete=t>=1;
    for(const track of tracks){
        const samples=USAGE_WIND_FLOW.sample(track,distance);
        const head=USAGE_WIND_FLOW.positionAt(track,distance);
        const tail=USAGE_WIND_FLOW.positionAt(track,distance-96);
        track.front.setAttribute('x1',tail);
        track.front.setAttribute('x2',head);
        const xy=(p,k)=>p.x.toFixed(2)+' '+p[k].toFixed(2);
        const path=(ps,k)=>ps.length?'M'+ps.map(p=>xy(p,k)).join(' L'):'';
        const line=path(samples,track.edge==='outer'?'b':'a');
        track.line.setAttribute('d',line);
        const fillPath=ps=>ps.length?path(ps,'a')+' L'+ps.slice().reverse().map(p=>xy(p,'b')).join(' L')+' Z':'';
        track.fill.setAttribute('d',fillPath(samples));
        // Feather the unoutlined edge with nested translucent sub-strips.
        // They stay between the same tested boundaries (no collision mask).
        for(let i=0;i<track.feathers.length;i++){
            const fraction=1-(i+1)/(track.feathers.length+1);
            const strip=samples.map(p=>track.edge==='outer'
                ? {...p,a:p.b+(p.a-p.b)*fraction}
                : {...p,b:p.a+(p.b-p.a)*fraction});
            track.feathers[i].setAttribute('d',fillPath(strip));
        }
    }
}
// Light is idle between short sweeps. No permanent frame loop; navigation,
// document visibility and reduced motion all stop work immediately.
let _usageWindLightTimer=0,_usageWindLightFrame=0,_usageWindLightEpoch=null;
const _usageWindLightPlan=[
    {name:'primary',first:180,duration:1600,pause:4700},
    {name:'secondary',first:850,duration:1300,pause:5600},
    {name:'orbit',first:1750,duration:1250,pause:6200}
];
function _usageWindLightAllowed() {
    return Boolean(_usageWind&&_usageWind.complete&&_isStatisticsPageActive()&&
        !document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches);
}
function _usageWindLightId(name) {
    return 'usage-flow-light'+(name==='primary'?'':'-'+name);
}
function _usageWindLightClear(name) {
    for(const cfg of _usageWindLightPlan){
        if(name&&name!==cfg.name)continue;
        const path=document.getElementById(_usageWindLightId(cfg.name));
        if(path)path.setAttribute('d','');
    }
}
function _usageWindLightStop() {
    clearTimeout(_usageWindLightTimer);cancelAnimationFrame(_usageWindLightFrame);
    _usageWindLightTimer=0;_usageWindLightFrame=0;_usageWindLightEpoch=null;
    _usageWindLightClear();
}
function _usageWindLightPaint(phase,name='primary') {
    if(!_usageWindLightAllowed()){_usageWindLightClear();return;}
    const track=_usageWind.tracks.find(t=>t.name===name);
    if(!track)return;
    const points=USAGE_WIND_FLOW.lightSegment(track,phase,_usageWind.revealedDistance);
    const id=_usageWindLightId(name),path=document.getElementById(id),gradient=document.getElementById(id+'-gradient');
    if(points.length<2){path.setAttribute('d','');return;}
    gradient.setAttribute('x1',points[0].x);gradient.setAttribute('x2',points.at(-1).x);
    const key=track.edge==='outer'?'b':'a';
    if(name!=='primary'){
        const fade=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
        path.setAttribute('stroke-opacity',fade(phase/.15)*fade((1-phase)/.15));
    }
    path.setAttribute('d','M'+points.map(p=>p.x.toFixed(2)+' '+p[key].toFixed(2)).join(' L'));
}
function _usageWindLightPhase(cfg,elapsed) {
    const local=elapsed-cfg.first,cycle=cfg.duration+cfg.pause;
    if(local<0)return {active:false,wait:-local};
    const offset=local%cycle;
    return offset<cfg.duration?{active:true,phase:offset/cfg.duration,wait:0}:{active:false,wait:cycle-offset};
}
// One shared scheduler, independently offset accents, no RAF in idle gaps.
function _usageWindLightPaintAt(elapsed) {
    let active=false,wait=Infinity;
    for(const cfg of _usageWindLightPlan){
        const state=_usageWindLightPhase(cfg,elapsed);
        if(state.active){active=true;_usageWindLightPaint(state.phase,cfg.name);}
        else{wait=Math.min(wait,state.wait);_usageWindLightClear(cfg.name);}
    }
    return {active,wait};
}
function _usageWindLightTick(now) {
    _usageWindLightFrame=0;
    if(!_usageWindLightAllowed()){_usageWindLightStop();return;}
    if(_usageWindLightEpoch===null)_usageWindLightEpoch=now;
    const state=_usageWindLightPaintAt(now-_usageWindLightEpoch);
    if(state.active)_usageWindLightFrame=requestAnimationFrame(_usageWindLightTick);
    else _usageWindLightTimer=setTimeout(()=>{
        _usageWindLightTimer=0;
        if(_usageWindLightAllowed())_usageWindLightFrame=requestAnimationFrame(_usageWindLightTick);
    },Math.max(12,state.wait));
}
function _usageWindLightSchedule(delay=0) {
    if(!_usageWindLightAllowed()||_usageWindLightTimer||_usageWindLightFrame)return;
    _usageWindLightTimer=setTimeout(()=>{
        _usageWindLightTimer=0;
        if(_usageWindLightAllowed())_usageWindLightFrame=requestAnimationFrame(_usageWindLightTick);
    },delay);
}
function _usageWindLightVisibility() {
    if(_usageWindLightAllowed())_usageWindLightSchedule(400);
    else _usageWindLightStop();
}
document.addEventListener('visibilitychange',_usageWindLightVisibility);
if(typeof MutationObserver!=='undefined'){
    const statisticsPage=document.getElementById('statistics-page');
    if(statisticsPage)new MutationObserver(_usageWindLightVisibility)
        .observe(statisticsPage,{attributes:true,attributeFilter:['class']});
}
const _usageWindMotionPreference=matchMedia('(prefers-reduced-motion: reduce)');
if(_usageWindMotionPreference.addEventListener)
    _usageWindMotionPreference.addEventListener('change',_usageWindLightVisibility);
function _usageWindTick(now) {
    _usageWindFrame = 0;
    if (!_isStatisticsPageActive()) return;
    if (_usageWindStart === null) _usageWindStart = now;
    const t = Math.max(0, Math.min(1,(now-_usageWindStart)/_usageWindDuration));
    _usageWindPaint(t);
    if (t<1) _usageWindFrame=requestAnimationFrame(_usageWindTick);
    else _usageWindLightSchedule();
}
function _usageLayoutFlow() {
    const hero=document.querySelector('.usage-kpis'), dial=document.querySelector('.kpi-cache');
    const svg=document.querySelector('.usage-flow');
    if (!hero || !dial || !svg) return;
    const h=hero.getBoundingClientRect(), d=dial.getBoundingClientRect();
    if (!h.width || !h.height || !d.width || !d.height) return;
    const w=h.width, height=h.height, cx=d.left-h.left+d.width/2, cy=d.top-h.top+d.height/2;
    const r=Math.min(d.width,d.height)*.527;
    const key=[w,height,cx,cy,r].join('/');
    if (!_usageWind || _usageWind.key!==key) {
        const tracks=USAGE_WIND_FLOW.makeTracks(w,cx,cy,r).map(track=>{
            const prefix=track.name==='primary'?'usage-flow-main':track.name==='secondary'?'usage-flow-fold':'usage-flow-orbit';
            const line=document.getElementById(prefix+'-line'),fill=document.getElementById(prefix+'-fill');
            const feathers=[];
            fill.setAttribute('fill-opacity','.10');
            for(let i=0;i<5;i++){
                const id=prefix+'-feather-'+i;
                let layer=document.getElementById(id);
                if(!layer){
                    layer=fill.cloneNode(false);layer.id=id;
                    fill.parentNode.insertBefore(layer,line);
                }
                layer.setAttribute('fill-opacity','.17');
                feathers.push(layer);
            }
            const front=document.getElementById('usage-front-'+track.name);
            const frontMask=document.getElementById('usage-front-mask-'+track.name);
            const frontRect=document.getElementById('usage-front-rect-'+track.name);
            for(const node of [frontMask,frontRect]){
                node.setAttribute('x',-100);node.setAttribute('y',-100);
                node.setAttribute('width',w+200);node.setAttribute('height',height+200);
            }
            return {...track,line,fill,feathers,front};
        });
        _usageWind={key,tracks,cx,cy,r};
        // Fix shading in page coordinates; expanding the prefix must not
        // drag its gradient or create a separately fading downstream patch.
        for(const id of ['stats-flow-stroke','stats-orbit-stroke','stats-orbit-fill','stats-flow-fill','stats-fold-stroke','stats-fold-fill']){
            const g=document.getElementById(id);
            g.setAttribute('gradientUnits','userSpaceOnUse');
            g.setAttribute('x1','0');g.setAttribute('x2',w);
            g.setAttribute('y1','0');g.setAttribute('y2','0');
        }
        svg.setAttribute('viewBox','0 0 '+w+' '+height);
        const mask=document.getElementById('stats-flow-soft-edge'), rect=document.getElementById('usage-flow-mask-rect');
        mask.setAttribute('width',w+200);mask.setAttribute('height',height+200);
        rect.setAttribute('width',w+200);rect.setAttribute('height',height);
        _usageWindPaint(_usageWindStart===null ? 0 : Math.min(1,(performance.now()-_usageWindStart)/_usageWindDuration));
    }
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
        cancelAnimationFrame(_usageWindFrame);_usageWindFrame=0;_usageWindPaint(1);
    } else if (_usageWindStart===null && !_usageWindFrame) {
        _usageWindPaint(0);_usageWindFrame=requestAnimationFrame(_usageWindTick);
    }
    if (!_usageFlowObserver && typeof ResizeObserver!=='undefined') {
        _usageFlowObserver=new ResizeObserver(_usageLayoutFlow);
        _usageFlowObserver.observe(hero);_usageFlowObserver.observe(dial);
    }
}

function openStatistics() {
    const main = document.getElementById("main-page");
    const games = document.getElementById("games-page");
    const page = document.getElementById("statistics-page");
    if (main) main.classList.remove("active");
    if (games) games.classList.remove("active");
    if (page) {
        if (!page.classList.contains("active")) {
            _usageWindLightStop();
            cancelAnimationFrame(_usageWindFrame); _usageWindFrame=0; _usageWindStart=null;
            if(_usageWind)_usageWind.complete=false;
            page.scrollTop = 0;
            if (!_usageData) document.getElementById("statistics-content").hidden = true;
            page.querySelectorAll("details[open]").forEach(details => details.open = false);
        }
        page.classList.add("active");
        _usageLayoutFlow();
    }
    if (typeof _setNavActive === "function") _setNavActive("statistics");
    _usageSyncRangeButtons();
    loadUsageStatistics();
    if (!_usageRefreshTimer) {
        _usageRefreshTimer = setInterval(function() {
            if (_isStatisticsPageActive()) loadUsageStatistics(true);
        }, 60000);
    }
}

function closeStatistics() {
    _usageRequestSeq += 1;
    _usageLoading = false;
    const page = document.getElementById("statistics-page");
    if (page) page.classList.remove("active");
    const loading = document.getElementById("statistics-loading");
    if (loading) loading.hidden = true;
    if (_usageRefreshTimer) {
        clearInterval(_usageRefreshTimer);
        _usageRefreshTimer = null;
    }
}

function _isStatisticsPageActive() {
    const page = document.getElementById("statistics-page");
    return Boolean(page && page.classList.contains("active"));
}

function _usageSyncRangeButtons() {
    document.querySelectorAll(".range-btn").forEach(function(button) {
        const active = button.dataset.range === _usageRange;
        button.classList.toggle("active", active);
        button.setAttribute("aria-pressed", active ? "true" : "false");
    });
}

function selectUsageRange(rangeKey) {
    _usageRange = ["latest", "7d", "30d", "90d", "all"].includes(rangeKey) ? rangeKey : "latest";
    _usageSyncRangeButtons();
    loadUsageStatistics(true);
}

async function loadUsageStatistics(force) {
    if (!_isStatisticsPageActive()) return;
    if (!window.pywebview || !pywebview.api || !pywebview.api.get_usage_statistics) return;
    if (_usageLoading && !force) return;
    _usageLoading = true;
    const sequence = ++_usageRequestSeq;
    const loading = document.getElementById("statistics-loading");
    if (loading) loading.hidden = false;
    try {
        const data = await pywebview.api.get_usage_statistics(_usageRange);
        if (sequence !== _usageRequestSeq) return;
        _usageData = data || null;
        renderUsageStatistics(_usageData);
    } catch (error) {
        if (sequence !== _usageRequestSeq) return;
        const message = error && error.message ? error.message : String(error || "");
        if (typeof pushLog === "function") pushLog("error", _usageText("统计读取失败") + ": " + message);
    } finally {
        if (sequence === _usageRequestSeq) {
            if (loading) loading.hidden = true;
            _usageLoading = false;
        }
    }
}

function renderUsageStatistics(data) {
    const payload = data || {};
    const summary = payload.summary || {};
    const hasData = Number(summary.run_count || 0) > 0;
    const content = document.getElementById("statistics-content");
    const empty = document.getElementById("statistics-empty");
    if (content) content.hidden = !hasData;
    if (empty) empty.hidden = hasData;

    const updated = document.getElementById("statistics-updated");
    if (updated) {
        updated.textContent = payload.to
            ? _usageText("更新于") + " " + String(payload.to).replace("T", " ")
            : _usageText("等待读取");
    }
    if (!hasData) return;
    _usageLayoutFlow();

    _usageAnimateNumber("usage-success-runs", summary.run_count, _usageCount);
    _usageAnimateNumber("usage-total-tokens", summary.total_tokens, _usageCompactCount);
    _usageAnimateNumber("usage-display-cost", summary.display_cost_cny, _usageCost);
    const cacheRate = Math.min(100, Math.max(0, Number(summary.cache_hit_rate || 0) * 100));
    const ring = document.getElementById("usage-cache-ring");
    if (ring) ring.style.setProperty("--cache-progress", String(Number.isFinite(cacheRate) ? cacheRate : 0));
    _usageAnimateNumber("usage-cache-rate", cacheRate, function(value) {
        return value.toFixed(1) + "%";
    });

    _usageSetText("usage-run-detail", _usageCount(summary.translated_texts) + " / " + _usageCount(summary.total_texts) + " 条文本");
    _usageSetText("usage-token-detail", "输入 " + _usageCompactCount(summary.input_tokens) + " · 输出 " + _usageCompactCount(summary.output_tokens));
    _usageSetText("usage-cost-detail", _usageCostKindLabel(summary.display_cost_kind));
    _usageSetText("usage-cache-detail", "命中 " + _usageCount(summary.cache_hit_count) + " · 未命中 " + _usageCount(summary.cache_miss_count));
    _usageAnimateNumber("usage-api-requests", summary.api_request_count, _usageCount);
    _usageAnimateNumber("usage-prompt-cache", summary.prompt_cache_hit_tokens, _usageCompactCount);
    _usageAnimateNumber("usage-saved-cost", summary.estimated_saved_cost_cny, _usageCost);

    _usageSetText("usage-fold-trend-count", _usageCount(summary.run_count) + " " + _usageText("个任务"));
    _usageSetText("usage-fold-provider-count", _usageCount((payload.providers || []).length) + " " + _usageText("个模型") + " / " + _usageCount((payload.engines || []).length) + " " + _usageText("个引擎"));
    _usageSetText("usage-fold-request-count", _usageCount(summary.api_request_count) + " " + _usageText("次 API 请求"));
    _usageSetText("usage-fold-run-count", _usageCount((payload.recent_runs || []).length) + " " + _usageText("部作品"));
    renderUsageTrend(payload.trend || []);
    renderUsageProviders(payload.providers || []);
    renderUsageEngines(payload.engines || []);
    renderUsageRuns(payload.recent_runs || []);
}

function _usageSetText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

function _usageCostKindLabel(kind) {
    if (kind === "local") return "本地模型 · 不计 API 费用";
    if (kind === "actual") return "服务商实际用量";
    if (kind === "estimated") return "按模型价格估算";
    if (kind === "mixed") return "实际、估算与本地记录合计";
    return "暂无费用";
}

function _usageTitleSourceLabel(source) {
    const labels = {
        steam_manifest: "Steam 作品信息",
        rpgmaker_json: "游戏标题数据",
        rpgmaker_ini: "游戏配置标题",
        godot: "Godot 项目标题",
        renpy: "Ren'Py 项目标题",
        package_json: "应用标题数据",
        exe_version_info: "EXE 产品信息",
        directory_fallback: "目录名兜底",
        pipeline: "管线标题",
    };
    return labels[String(source || "")] || "作品标题";
}

function renderUsageTrend(items) {
    const target = document.getElementById("usage-trend");
    if (!target) return;
    if (!items.length) {
        target.innerHTML = '<div class="usage-no-data">选定范围内没有成功记录</div>';
        return;
    }
    const maxTokens = Math.max.apply(null, items.map(item => Number(item.tokens || 0)).concat([1]));
    const maxCost = Math.max.apply(null, items.map(item => Number(item.cost_cny || 0)).concat([0.000001]));
    target.innerHTML = items.map(function(item, index) {
        const tokenHeight = Math.max(0, Number(item.tokens || 0) / maxTokens * 100);
        const rawCost = Number(item.cost_cny || 0);
        const costHeight = rawCost > 0 ? rawCost / maxCost * 100 : 0;
        const title = String(item.date || "") + " · " + _usageCount(item.tokens) + " Token · " + _usageCost(rawCost);
        return '<div class="usage-trend-column" title="' + _usageEscape(title) + '">' +
            '<div class="usage-bar-pair"><i class="usage-bar-token' + (tokenHeight ? '' : ' zero') + '" style="--bar-height:' + tokenHeight + '%;--bar-index:' + Math.min(index, 12) + '"></i>' +
            '<i class="usage-bar-cost' + (costHeight ? '' : ' zero') + '" style="--bar-height:' + costHeight + '%;--bar-index:' + Math.min(index, 12) + '"></i></div>' +
            '<span>' + _usageEscape(String(item.date || "").slice(5)) + '</span></div>';
    }).join("");
}

function renderUsageProviders(items) {
    const target = document.getElementById("usage-providers");
    if (!target) return;
    if (!items.length) {
        target.innerHTML = '<div class="usage-no-data">暂无模型记录</div>';
        return;
    }
    const maxTokens = Math.max.apply(null, items.map(item => Number(item.tokens || 0)).concat([1]));
    target.innerHTML = items.slice(0, 6).map(function(item, index) {
        const label = String(item.provider || "未知") + " · " + String(item.model || "未知");
        const width = Math.max(0, Number(item.tokens || 0) / maxTokens * 100);
        return '<div class="usage-rank-row"><div class="usage-rank-line"><span title="' + _usageEscape(label) + '">' +
            _usageEscape(label) + '</span><strong>' + _usageCompactCount(item.tokens) + '</strong></div>' +
            '<div class="usage-rank-track"><i style="--bar-width:' + width + '%;--bar-index:' + index + '"></i></div>' +
            '<small>' + _usageCount(item.runs) + ' 个成功作品 · ' + _usageCost(item.cost_cny) + '</small></div>';
    }).join("");
}

function renderUsageEngines(items) {
    const target = document.getElementById("usage-engines");
    if (!target) return;
    if (!items.length) {
        target.innerHTML = '<div class="usage-no-data">暂无引擎记录</div>';
        return;
    }
    const maxRuns = Math.max.apply(null, items.map(item => Number(item.runs || 0)).concat([1]));
    target.innerHTML = items.slice(0, 6).map(function(item, index) {
        const width = Math.max(0, Number(item.runs || 0) / maxRuns * 100);
        const engine = _usageText(item.engine || "未知");
        return '<div class="usage-rank-row engine"><div class="usage-rank-line"><span>' + _usageEscape(engine) +
            '</span><strong>' + _usageCount(item.runs) + '</strong></div>' +
            '<div class="usage-rank-track"><i style="--bar-width:' + width + '%;--bar-index:' + index + '"></i></div>' +
            '<small>' + _usageCount(item.translated) + ' / ' + _usageCount(item.texts) + ' 条文本</small></div>';
    }).join("");
}

function renderUsageRuns(items) {
    const target = document.getElementById("usage-runs");
    if (!target) return;
    if (!items.length) {
        target.innerHTML = '<tr><td colspan="6" class="usage-no-data">暂无成功作品</td></tr>';
        return;
    }
    target.innerHTML = items.map(function(item) {
        const title = String(item.game_title || "未命名作品");
        const provider = String(item.provider || "未知") + " · " + String(item.model || "未知");
        const completed = String(item.completed_at || "").replace("T", " ");
        const costLabel = item.cost_kind === "local" ? "本地" : item.cost_kind === "actual" ? "实际" : "估算";
        return '<tr><td class="run-game" title="' + _usageEscape(title) + '"><strong>' + _usageEscape(title) +
            '</strong><small>' + _usageEscape(_usageTitleSourceLabel(item.title_source)) + '</small></td>' +
            '<td><span class="engine-badge">' + _usageEscape(_usageText(item.engine || "未知")) + '</span></td>' +
            '<td class="run-model" title="' + _usageEscape(provider) + '">' + _usageEscape(provider) + '</td>' +
            '<td class="run-number">' + _usageCount(item.tokens) + '<small>' + (item.token_kind === "actual" ? "实际" : "估算") + '</small></td>' +
            '<td class="run-number">' + _usageCost(item.display_cost_cny) + '<small>' + costLabel + '</small></td>' +
            '<td class="run-time">' + _usageEscape(completed) + '</td></tr>';
    }).join("");
}
