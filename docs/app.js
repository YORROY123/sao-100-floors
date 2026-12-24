import { mountAincradScene } from './aincrad-scene.js';
import { initSaoVfx } from './sao-vfx.js?v=4';

const saoVfx = initSaoVfx();

const REPO_URL = 'https://github.com/waterdolphinkiller/sao-100-floors';
const PAGES_URL = 'https://waterdolphinkiller.github.io/sao-100-floors';
const rawLang = document.documentElement.dataset.lang;
const LANG = rawLang === 'en' ? 'en' : (rawLang === 'ja' ? 'ja' : 'zh');
const BASE = document.documentElement.dataset.base || '.';

function displayFloorName(f) {
  if (LANG === 'en' && f.name_en) return f.name_en;
  return f.name;
}

const COPY = {
  zh: {
    floorTitle: (f) => `第 ${f.floor} 層：${displayFloorName(f)}`,
    canon: '⭐ 原著錨點層',
    free: '✨ 全球自由原創',
    upper: '未竟傳說空白區',
    ruby: '紅玉宮頂點',
    dtFloor: '樓層編號',
    dtArea: '圓盤直徑與面積',
    dtKeeper: '現任層主（Floor Keeper）',
    areaVal: (d, a) => `${d.toFixed(2)} km · 約 ${a} km²`,
    openKeeper: '虛位以待 — 等你來認領',
    noteHasFolder: '該樓層已建立結構化檔案骨架，包含地圖拓撲、Boss 機制、全感官環境參數（environment.yaml）與配樂規格。歡迎檢視並透過 PR 擴寫支線、NPC 與環境細節。',
    noteOpen: '此樓層目前仍為未開拓狀態。認領成為層主即可主導其生態、主城建築與守層 Boss，並可將自己的原創角色設為常駐 NPC。',
    btnView: (n) => `檢視第 ${n} 層檔案 ↗`,
    btnClaim: (n) => `認領第 ${n} 層成為層主 ↗`,
    btnPolicy: '設定修改規則',
    btnPlay: '🎮 Link Start · 複製 AI 試玩提示詞',
    btnPlayCopied: '✓ 已複製！貼給 AI 即可潛行試玩',
    claimTitle: (pad, name) => `[Floor Claim] 認領第 ${pad} 層：${name}`,
    statusText: (s, raw) => raw,
    cardAlt: (h) => `SAO 100 Floors 建造者 @${h} 狀態卡`,
    tierFounder: 'FOUNDER EDITION // 創始建築師',
    tierLA: (n) => `LAST ATTACK BONUS × ${n} // 終結者`,
    tierKeeper: 'FLOOR KEEPER // 樓層守護者',
    tierContrib: 'AINCRAD BUILDER // 貢獻者',
    noBuilders: '找不到符合條件的建造者',
    noFloorsTag: '跨層架構 / 規格貢獻',
    btnCopyCard: '📋 複製 GitHub 貼卡碼',
    btnCopiedCard: '✓ 已複製 Markdown！可直接貼到 Profile',
    playPrompt: (f, pad) => [
      `【SYSTEM: LINK START — SAO 100 Floors 第 ${f.floor} 層沉浸模擬】`,
      `你現在是艾恩葛朗特世界模擬引擎（GM），請嚴格遵守無魔法、重物理與五感回饋的設定，帶領我進入第 ${f.floor} 層「${f.name}」（層主：${f.keeper || '社群共創'}）。`,
      `請參考以下開源規格檔：`,
      `- 樓層總覽：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/README.md`,
      `- 全感官環境：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/environment.yaml`,
      `- 守層 Boss：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/boss.md`,
      `要求：每個場景都要寫出風向、氣溫、氣味、地面觸感與聲景；戰鬥嚴守劍技硬直與 Switch 戰術。現在讓我踏出轉移門，開始冒險！`
    ].join('\n')
  },
  en: {
    floorTitle: (f) => `Floor ${f.floor}: ${displayFloorName(f)}`,
    canon: '⭐ Canon Anchor',
    free: '✨ Open Original Tier',
    upper: 'Uncharted F76–F99',
    ruby: 'Ruby Palace Apex',
    dtFloor: 'Floor Index',
    dtArea: 'Diameter & Area',
    dtKeeper: 'Floor Keeper',
    areaVal: (d, a) => `${d.toFixed(2)} km · ~${a} km²`,
    openKeeper: 'Open — Claim this floor',
    noteHasFolder: 'This floor already includes structured specs for spatial layout, boss mechanics, full-sensory environment parameters (environment.yaml), and music briefs. Submit a PR to expand quests, NPCs, or translations.',
    noteOpen: 'This floor is currently uncharted. Claim it as Floor Keeper to shape its biome, town architecture, and Floor Boss — and enshrine your original character as a resident NPC.',
    btnView: (n) => `Inspect Floor ${n} Specs ↗`,
    btnClaim: (n) => `Claim Floor ${n} ↗`,
    btnPolicy: 'Lore Edit Policy',
    btnPlay: '🎮 Link Start · Copy AI Play Prompt',
    btnPlayCopied: '✓ Copied! Paste into any AI to play',
    claimTitle: (pad, name) => `[Floor Claim] Claim Floor ${pad}: ${name}`,
    statusText: (s) => ({ complete: 'Aincrad Gold', beta3d: '3D Playable Beta', review: 'Spec Complete', draft: 'In Progress', open: 'Open' }[s] || 'Open'),
    cardAlt: (h) => `SAO 100 Floors Builder Card for @${h}`,
    tierFounder: 'FOUNDER EDITION // ARCHITECT',
    tierLA: (n) => `LAST ATTACK BONUS × ${n}`,
    tierKeeper: 'FLOOR KEEPER // TERRITORY CUSTODIAN',
    tierContrib: 'AINCRAD BUILDER // CONTRIBUTOR',
    noBuilders: 'No matching builders found',
    noFloorsTag: 'Cross-Floor Architecture / Specs',
    btnCopyCard: '📋 Copy Card Markdown',
    btnCopiedCard: '✓ Markdown Copied! Paste into Profile',
    playPrompt: (f, pad) => [
      `[SYSTEM: LINK START — SAO 100 Floors Immersive Simulation · Floor ${f.floor}]`,
      `Act as the Aincrad World Simulation Engine (GM) for Floor ${f.floor}: "${displayFloorName(f)}" (Keeper: ${f.keeper || 'Community'}).`,
      `Strictly follow the magic-free, sensory-first open-source specifications:`,
      `- Floor Overview: https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/README.md`,
      `- Sensory Physics: https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/environment.yaml`,
      `- Floor Boss: https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/boss.md`,
      `Describe real wind, temperature, scents, surface texture, and soundscapes every turn; enforce Sword Skill delay and Switch tactics in combat. Begin as I step through the Teleport Gate!`
    ].join('\n')
  },
  ja: {
    floorTitle: (f) => `第 ${f.floor} 層：${displayFloorName(f)}`,
    canon: '⭐ 原作アンカー層',
    free: '✨ 自由創作エリア',
    upper: '未踏伝説エリア F76–F99',
    ruby: '紅玉宮（最上層）',
    dtFloor: '階層番号',
    dtArea: '円盤直径と面積',
    dtKeeper: 'フロアキーパー（層主）',
    areaVal: (d, a) => `${d.toFixed(2)} km · 約 ${a} km²`,
    openKeeper: '募集中 — 立候補できます',
    noteHasFolder: 'この階層にはマップ構造、ボス仕様、五感環境パラメータ（environment.yaml）、音楽仕様のベースファイルが揃っています。PR でクエスト・NPC・日本語訳の追加も歓迎します。',
    noteOpen: 'この階層は未開拓です。フロアキーパーに立候補して、生態系・街並み・フロアボスを設計し、あなたのオリジナルキャラを常駐 NPC として登録できます。',
    btnView: (n) => `第 ${n} 層のファイルを見る ↗`,
    btnClaim: (n) => `第 ${n} 層の層主に立候補 ↗`,
    btnPolicy: '設定改定ルール',
    btnPlay: '🎮 Link Start · AI 潜行プロンプトをコピー',
    btnPlayCopied: '✓ コピー完了！AI に貼ってすぐ冒険できます',
    claimTitle: (pad, name) => `[Floor Claim] 第 ${pad} 層 立候補：${name}`,
    statusText: (s) => ({ complete: '🟢 攻略級完成', beta3d: '🟣 3D 実機公開中', review: '🔵 仕様完了・審査中', draft: '🟡 開発中', open: '⬜ 募集中' }[s] || '⬜ 募集中'),
    cardAlt: (h) => `SAO 100 Floors ビルダー @${h} ステータスカード`,
    tierFounder: 'FOUNDER EDITION // 創設アーキテクト',
    tierLA: (n) => `LAST ATTACK BONUS × ${n} // LA 称号`,
    tierKeeper: 'FLOOR KEEPER // 階層守護者',
    tierContrib: 'AINCRAD BUILDER // 貢献者',
    noBuilders: '該当するビルダーが見つかりません',
    noFloorsTag: '横断アーキテクチャ / 共通仕様',
    btnCopyCard: '📋 GitHub カード用 Markdown をコピー',
    btnCopiedCard: '✓ コピー完了！Profile README に貼れます',
    playPrompt: (f, pad) => [
      `【SYSTEM: LINK START — SAO 100 Floors 第 ${f.floor} 層フルダイブ模擬】`,
      `あなたはアインクラッドのワールド・ゲームマスター（GM）です。魔法なし・物理法則と五感描写重視のオープンソース仕様に厳密に従い、第 ${f.floor} 層「${displayFloorName(f)}」（層主：${f.keeper || 'コミュニティ共創'}）へ私を案内してください。`,
      `参照する公式仕様ファイル：`,
      `- 階層概要：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/README.md`,
      `- 五感環境：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/environment.yaml`,
      `- フロアボス：https://raw.githubusercontent.com/waterdolphinkiller/sao-100-floors/main/floors/floor-${pad}/boss.md`,
      `条件：毎ターン風向き・気温・香り・床面の感触・サウンドスケープを描写し、戦闘ではソードスキルの硬直とスイッチ戦術を厳守すること。では転移門から一歩踏み出します！`
    ].join('\n')
  }
};

const T = COPY[LANG];

/* ============================================================================
   CANON SAO CRYSTAL MENU CHIME SYNTHESIZER (Zero-Dependency Web Audio API)
   ============================================================================ */
let sfxEnabled = false;
let sfxCtx = null;

try {
  sfxEnabled = localStorage.getItem('sao_ui_sfx') === '1';
} catch {}

function syncSfxButton() {
  const btn = document.getElementById('sao-sfx-toggle');
  if (!btn) return;
  btn.classList.toggle('on', sfxEnabled);
  btn.setAttribute('aria-pressed', sfxEnabled ? 'true' : 'false');
}

function playSaoChime(kind = 'select') {
  if (!sfxEnabled) return;
  try {
    if (!sfxCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      sfxCtx = new AC();
    }
    if (sfxCtx.state === 'suspended') sfxCtx.resume();
    const now = sfxCtx.currentTime;
    const notes = kind === 'confirm'
      ? [1046.5, 1567.98, 2093.0]
      : (kind === 'tick' ? [1396.91] : [1318.51, 1760.0]);
    notes.forEach((freq, i) => {
      const osc = sfxCtx.createOscillator();
      const gain = sfxCtx.createGain();
      osc.type = 'sine';
      const t0 = now + i * 0.042;
      osc.frequency.setValueAtTime(freq, t0);
      gain.gain.setValueAtTime(0.0005, t0);
      gain.gain.linearRampToValueAtTime(kind === 'tick' ? 0.032 : 0.055, t0 + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0004, t0 + 0.22);
      osc.connect(gain).connect(sfxCtx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.24);
    });
  } catch {}
}

document.getElementById('sao-sfx-toggle')?.addEventListener('click', () => {
  sfxEnabled = !sfxEnabled;
  try { localStorage.setItem('sao_ui_sfx', sfxEnabled ? '1' : '0'); } catch {}
  syncSfxButton();
  if (sfxEnabled) playSaoChime('confirm');
  saoVfx.showSaoToast(
    sfxEnabled
      ? (LANG === 'en' ? 'CARDINAL AUDIO // CHIME SFX ON' : (LANG === 'ja' ? 'CARDINAL AUDIO // クリスタル効果音 ON' : 'CARDINAL AUDIO // 原著水晶音效已開啟'))
      : (LANG === 'en' ? 'CARDINAL AUDIO // MUTED' : (LANG === 'ja' ? 'CARDINAL AUDIO // 効果音ミュート' : 'CARDINAL AUDIO // 選單音效已靜音'))
  );
});
syncSfxButton();

/* Sky Time-of-Day Button Chime & System Beam Toast */
const TIME_LABELS = {
  zh: { dawn: '拂曉 DAWN', day: '白晝 DAY', dusk: '黃昏 DUSK', night: '星夜 NIGHT', live: '實時天穹 LIVE' },
  en: { dawn: 'DAWN', day: 'DAYLIGHT', dusk: 'DUSK', night: 'STARRY NIGHT', live: 'LIVE CLOCK' },
  ja: { dawn: '夜明け DAWN', day: '昼 DAY', dusk: '黄昏 DUSK', night: '星夜 NIGHT', live: 'リアルタイム LIVE' }
};
document.querySelectorAll('.time-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    playSaoChime('select');
    const lbl = TIME_LABELS[LANG]?.[btn.dataset.time] || btn.dataset.time;
    saoVfx.showSaoToast(`AINCRAD SKY SYNC // ${lbl}`);
  });
});

/* ============================================================================
   STATE & TOPBAR / SCROLL PROGRESS / CIRCULAR SPINE NAV
   ============================================================================ */
let allFloors = [];
let activeFilter = 'all';
let searchQuery = '';
let selectedFloorNum = 1;
let highlight3DFloor = null;

const topbar = document.getElementById('topbar');
const progressEl = document.getElementById('scroll-progress');
window.addEventListener('scroll', () => {
  const y = window.scrollY;
  if (topbar) topbar.classList.toggle('scrolled', y > 36);
  if (progressEl) {
    const docH = document.documentElement.scrollHeight - window.innerHeight;
    progressEl.style.width = docH > 0 ? `${Math.min(100, (y / docH) * 100)}%` : '0%';
  }
}, { passive: true });

/* Calm Editorial Reveal */
const revealObs = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
      revealObs.unobserve(entry.target);
    }
  });
}, { threshold: 0.12 });
document.querySelectorAll('.reveal').forEach(el => revealObs.observe(el));

/* Canon SAO Circular Spine Active Section Tracking */
const spineBtns = Array.from(document.querySelectorAll('.sao-spine-btn[data-section]'));
if (spineBtns.length) {
  const sectionObs = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const id = entry.target.id;
        spineBtns.forEach(b => b.classList.toggle('active', b.dataset.section === id));
      }
    });
  }, { rootMargin: '-35% 0px -45% 0px', threshold: 0.05 });

  ['top', 'architecture', 'showcase', 'atlas', 'governance'].forEach(id => {
    const el = document.getElementById(id);
    if (el) sectionObs.observe(el);
  });

  document.querySelectorAll('.sao-spine-btn').forEach(btn => {
    btn.addEventListener('click', () => playSaoChime('select'));
  });
}

/* ============================================================================
   100-FLOOR ATLAS INSPECTOR
   ============================================================================ */
const FLOOR_DEMOS = {
  1:  { zh: '⚔️ Link Start · 進入 3D 實機試玩', en: '⚔️ Link Start · Play 3D Floor 001', ja: '⚔️ Link Start · 第1層 3D実機をプレイ' },
  3:  { zh: '🌲 Link Start · 進入第 3 層迷霧森林 3D 漫遊', en: '🌲 Link Start · Explore Floor 003 Mist Forest 3D', ja: '🌲 Link Start · 第3層 迷霧の森 3D散策' },
  5:  { zh: '🍄 Link Start · 進入第 5 層卡爾路因 3D 原型（含迷宮）', en: '🍄 Link Start · Explore Floor 005 Karluin 3D & Labyrinth', ja: '🍄 Link Start · 第5層 カルルイン 3D原型（迷宮付）' },
  7:  { zh: '🏟️ Link Start · 試玩第 7 層鬥技場 3D 機關原型', en: '🏟️ Link Start · Play Floor 007 Arena 3D Prototype', ja: '🏟️ Link Start · 第7層 常夏カジノ＆闘技場 3D' },
  8:  { zh: '🌬️ Link Start · 進入第 8 層風車高台／雲海崖 3D 世界', en: '🌬️ Link Start · Explore Floor 008 Windmill Plateau 3D', ja: '🌬️ Link Start · 第8層 風車高台／雲海崖 3Dワールド' },
  10: { zh: '🎋 Link Start · 進入第 10 層和風竹林 3D 實機', en: '🎋 Link Start · Play Floor 010 Bamboo Forest 3D', ja: '🎋 Link Start · 第10層 和風竹林 3D実機' },
  11: { zh: '🌉 Link Start · 試玩第 11 層載重吊橋互動 Demo', en: '🌉 Link Start · Play Floor 011 Suspension Bridge Demo', ja: '🌉 Link Start · 第11層 荷重吊橋 2Dデモ' },
  15: { zh: '🌊 Link Start · 進入第 15 層 3D 完整世界', en: '🌊 Link Start · Play 3D Floor 015 World', ja: '🌊 Link Start · 第15層 潮汐塩峡 3Dワールド', enQuery: '?lang=en', jaQuery: '?lang=en' },
  16: { zh: '🌿 Link Start · 進入第 16 層濕木雨林與鱷魚王 3D 世界', en: '🌿 Link Start · Play Floor 016 Wetwood & Crocodile King 3D', ja: '🌿 Link Start · 第16層 湿木雨林とワニ王 3Dワールド', enQuery: '?lang=en', jaQuery: '?lang=en' },
  20: {
    entry: '3d.html',
    zh: '☀️ Link Start · 進入第 20 層太陽平原 3D 世界',
    en: '☀️ Link Start · Play Floor 020 Sunlit Plains 3D',
    ja: '☀️ Link Start · 第20層 太陽平原 3Dワールド',
    secondary: { entry: '', zh: '☀️ 第 20 層 2D 機制原型入口', en: '☀️ Floor 020 2D Prototype', ja: '☀️ 第20層 2D 原型入口' }
  },
  24: { zh: '⛵ Link Start · 進入第 24 層帕納雷澤與決鬥小島 3D 世界', en: '⛵ Link Start · Play Floor 024 Panareze & Duel Island 3D', ja: '⛵ Link Start · 第24層 パナレーゼ＆決闘小島 3Dワールド' },
  27: { zh: '🐉 Link Start · 進入第 27 層龍眠溪谷真 3D 版', en: '🐉 Link Start · Play Floor 027 Dragon-Sleep 3D', ja: '🐉 Link Start · 第27層 龍眠渓谷 真3D版' },
  28: { zh: '🐺 Link Start · 試玩第 28 層狼之原 3D 嗅跡原型', en: '🐺 Link Start · Play Floor 028 Wolf Plains 3D', ja: '🐺 Link Start · 第28層 狼之原 3D原型' },
  30: { zh: '☔ Link Start · 進入第 30 層 3D 完整世界', en: '☔ Link Start · Play 3D Floor 030 World', ja: '☔ Link Start · 第30層 三十雨鐘 3Dワールド', enQuery: '?lang=en', jaQuery: '?lang=en' },
  31: { zh: '🏰 Link Start · 進入第 31 層灰石鎮與雙徽要塞 3D 世界', en: '🏰 Link Start · Explore Floor 031 Greystone 3D World', ja: '🏰 Link Start · 第31層 灰石鎮＆双徽要塞 3Dワールド' },
  32: { zh: '🌄 Link Start · 試玩第 32 層藏風谷晨市探索機制原型', en: '🌄 Link Start · Play Floor 032 Morning Market Exploration Prototype', ja: '🌄 Link Start · 第32層 蔵風谷 朝市3D原型', enQuery: '?lang=en', jaQuery: '?lang=en' },
  34: { zh: '🏹 Link Start · 進入第 34 層哨站鎮 3D 世界', en: '🏹 Link Start · Explore Floor 034 Outpost Town 3D', ja: '🏹 Link Start · 第34層 哨站タウン 3D' },
  40: { zh: '⛓️ Link Start · 進入第 40 層監獄都市 3D 試作', en: '⛓️ Link Start · Explore Floor 040 Jaileum 3D', ja: '⛓️ Link Start · 第40層 監獄都市 3D試作' },
  41: { zh: '🏖️ 進入白貓小鎮 3D 漫遊', en: '🏖️ Explore Whitecat Coast in 3D', ja: '🏖️ 白猫の街 3D散策へ', enQuery: '?lang=en', jaQuery: '?lang=en' },
  43: { zh: '🌸 Link Start · 瀏覽第 43 層星芒花海與孤塔 3D 地圖', en: '🌸 Link Start · Browse Floor 043 Starbloom 3D Map Viewer', ja: '🌸 Link Start · 第43層 星芒花海と孤塔 3Dマップ閲覧' },
  45: { zh: '💧 Link Start · 第 45 層琉璃水都 · 全層探索與澄階上城', en: '💧 Link Start · Floor 045 · Explore Glasswater & the Upper City', ja: '💧 Link Start · 第45層 瑠璃水都 3D探索' },
  46: { zh: '🐢 Link Start · 挑戰第 46 層無字殿院・倒影戰 3D Boss 切片', en: '🐢 Link Start · Play Floor 046 Wordless Hall 3D Boss Slice', ja: '🐢 Link Start · 第46層 無字殿院 3Dボス戦スライス' },
  47: { zh: '🌸 Link Start · 進入第 47 層繁花之城 3D 世界', en: '🌸 Link Start · Explore Floor 047 Floria 3D', ja: '🌸 Link Start · 第47層 花の街フロリア 3D' },
  49: { zh: '🏮 Link Start · 進入第 49 層暗夜交易道第三人稱 3D 世界', en: '🏮 Link Start · Play Floor 049 The Duskway 3D World', ja: '🏮 Link Start · 第49層 暗夜交易道 3Dワールド' },
  55: { zh: '🛡️ Link Start · 進入第 55 層格朗札姆 3D 世界', en: '🛡️ Link Start · Explore Floor 055 Grandzam 3D', ja: '🛡️ Link Start · 第55層 鋼鉄の街グランザム 3D' },
  56: { zh: '🪨 Link Start · 進入第 56 層帕尼村 3D 世界', en: '🪨 Link Start · Explore Floor 056 Pani Village 3D', ja: '🪨 Link Start · 第56層 パニ村 3Dワールド' },
  58: { zh: '🌫️ Link Start · 進入第 58 層琉璃汐城 3D 原型', en: '🌫️ Link Start · Explore Floor 058 Glass-Tide Citadel 3D', ja: '🌫️ Link Start · 第58層 瑠璃汐城 3D原型' },
  59: { zh: '🌬️ Link Start · 進入第 59 層丹納克與風之高原 3D 世界', en: '🌬️ Link Start · Explore Floor 059 Danac 3D World', ja: '🌬️ Link Start · 第59層 ダナク風の高原 3D' },
  60: { zh: '🧱 Link Start · 試玩第 60 層築夢之城 3D 建造原型', en: '🧱 Link Start · Play Floor 060 Dreamwright City 3D', ja: '🧱 Link Start · 第60層 築夢之城 3D原型' },
  61: { zh: '🏯 Link Start · 瀏覽第 61 層賽爾姆堡 3D 白模', en: '🏯 Link Start · Explore Floor 061 Selmburg 3D White-Box', ja: '🏯 Link Start · 第61層 セルムブルグ 3Dホワイトボックス' },
  68: { zh: '🔔 Link Start · 試玩第 68 層鐸瓦倫雙鐘開橋 3D 原型', en: '🔔 Link Start · Floor 068 Dolvarren Twin Bells 3D Prototype', ja: '🔔 Link Start · 第68層 双鐘開橋 3D原型', zhQuery: '?intro=1', enQuery: '?intro=1&lang=en', jaQuery: '?intro=1&lang=en' },
  73: { zh: '📚 Link Start · 試玩第 73 層回聲書塔 3D 原型', en: '📚 Link Start · Play Floor 073 Spire of Echoes 3D Prototype', ja: '📚 Link Start · 第73層 回声書塔 3Dプロトタイプ' },
  74: {
    entry: 'world/',
    zh: '🗝️ Link Start · 進入第 74 層卡姆戴特 3D 完整世界',
    en: '🗝️ Link Start · Explore Floor 074 Kamdet 3D World',
    ja: '🗝️ Link Start · 第74層 カムデット 3D完全ワールド',
    enQuery: '?lang=en',
    jaQuery: '?lang=en',
    secondary: {
      entry: '',
      zh: '🏠 第 74 層補給街與旅舍原型',
      en: '🏠 Floor 074 Inn Prototype',
      ja: '🏠 第74層 宿屋原型',
      enQuery: '?lang=en',
      jaQuery: '?lang=en'
    }
  },
  76: { zh: '⚡ Link Start · 進入第 76 層弧光之層 3D 世界', en: '⚡ Link Start · Explore Floor 076 Arcturia 3D', ja: '⚡ Link Start · 第76層 アークトゥリア 3D' },
  80: { zh: '☁️ Link Start · 進入第 80 層雲層穿破點 3D 世界', en: '☁️ Link Start · Explore Floor 080 Cloudbreak 3D', ja: '☁️ Link Start · 第80層 雲層突破点 3D' },
  84: { zh: '⭐ Link Start · 進入第 84 層星穹鋼鐵之城 3D 世界', en: '⭐ Link Start · Play 3D Floor 084 World', ja: '⭐ Link Start · 第84層 星穹鋼鉄之城 3D RPG' },
  85: { zh: '💧 Link Start · 進入第 85 層尼德拉特與清流石窟 3D 試玩', en: '💧 Link Start · Play Floor 085 Nidrat & Clearflow Grotto 3D', ja: '💧 Link Start · 第85層 ニドラト＆清流石窟 3Dデモ' },
  87: { zh: '🏛️ Link Start · 漫遊第 87 層銀蝕大地與摺鋼聖殿 3D 場景展示', en: '🏛️ Link Start · Walk Floor 087 Silverscour 3D Showcase', ja: '🏛️ Link Start · 第87層 銀蝕大地＆摺鋼聖殿 3D展示', enQuery: '?lang=en', jaQuery: '?lang=en' },
  90: { zh: '🕰️ Link Start · 進入第 90 層蒼穹迴廊 3D 實機世界', en: '🕰️ Link Start · Explore Floor 090 Celestial Corridor 3D World', ja: '🕰️ Link Start · 第90層 蒼穹回廊 3Dワールド' },
  93: { zh: '🌸 Link Start · 進入第 93 層未曉櫻庭與守誓騎士城 3D 試玩', en: '🌸 Link Start · Play Floor 093 Sakura Court 3D World', ja: '🌸 Link Start · 第93層 未暁桜庭＆守誓騎士城 3Dワールド', enQuery: '?lang=en', jaQuery: '?lang=en' }
};

function getDemoQuery(demo) {
  if (!demo) return '';
  if (LANG === 'en') return demo.enQuery || '';
  if (LANG === 'ja') return demo.jaQuery || demo.enQuery || '';
  return demo.zhQuery || '';
}

function getDemoHref(demo, pad) {
  const entry = demo?.entry || '';
  const query = getDemoQuery(demo);
  return `${BASE}/demos/floor-${pad}/${entry}${query}`;
}

function selectFloor(f, scrollToAtlas = false) {
  if (!f) return;
  selectedFloorNum = f.floor;
  document.querySelectorAll('.tier-bar').forEach(el => {
    el.classList.toggle('selected', Number(el.dataset.floor) === f.floor);
  });

  const pad = String(f.floor).padStart(3, '0');
  const area = (Math.PI * Math.pow(f.diameter_km / 2, 2)).toFixed(1);

  document.getElementById('d-code').textContent = `FLOOR ${pad} // Ø ${f.diameter_km.toFixed(2)} KM`;
  document.getElementById('d-title').textContent = T.floorTitle(f);

  const tags = [];
  tags.push(`<span class="tag ${f.status !== 'open' ? 'accent' : ''}">${T.statusText(f.status, f.status_label)}</span>`);
  tags.push(f.canon_anchor ? `<span class="tag accent">${T.canon}</span>` : `<span class="tag">${T.free}</span>`);
  if (f.floor >= 76 && f.floor <= 99) tags.push(`<span class="tag ruby">${T.upper}</span>`);
  if (f.floor === 100) tags.push(`<span class="tag ruby">${T.ruby}</span>`);
  document.getElementById('d-tags').innerHTML = tags.join('');

  document.getElementById('d-meta').innerHTML = `
    <div class="spec-row"><dt>${T.dtFloor}</dt><dd>Floor ${pad}</dd></div>
    <div class="spec-row"><dt>${T.dtArea}</dt><dd>${T.areaVal(f.diameter_km, area)}</dd></div>
    <div class="spec-row"><dt>${T.dtKeeper}</dt><dd>${f.keeper || T.openKeeper}</dd></div>
  `;

  document.getElementById('d-note').textContent = f.folder ? T.noteHasFolder : T.noteOpen;

  const actions = [];
  const demo = FLOOR_DEMOS[f.floor];
  if (demo) {
    const label = demo[LANG] || demo.zh;
    actions.push(`<a class="btn-ivory" href="${getDemoHref(demo, pad)}">${label}</a>`);
    if (demo.secondary) {
      const secLabel = demo.secondary[LANG] || demo.secondary.zh;
      actions.push(`<a class="btn-brass" href="${getDemoHref(demo.secondary, pad)}">${secLabel}</a>`);
    }
  } else if (f.has_demo) {
    const fallbackLabel =
      LANG === 'en'
        ? `🎮 Link Start · Play Floor ${pad} Demo`
        : LANG === 'ja'
          ? `🎮 Link Start · 第${f.floor}層 実機デモをプレイ`
          : `🎮 Link Start · 進入第 ${f.floor} 層實機試玩`;
    actions.push(`<a class="btn-ivory" href="${BASE}/demos/floor-${pad}/">${fallbackLabel}</a>`);
  }
  if (f.folder) {
    actions.push(`<a class="${actions.length ? 'btn-brass' : 'btn-ivory'}" href="${REPO_URL}/tree/main/floors/${f.folder}" target="_blank" rel="noopener">${T.btnView(f.floor)}</a>`);
    actions.push(`<button type="button" class="btn-brass" id="btn-link-start">${T.btnPlay}</button>`);
  } else {
    const title = encodeURIComponent(T.claimTitle(pad, f.name));
    actions.push(`<a class="btn-ivory" href="${REPO_URL}/issues/new?template=floor-claim.yml&title=${title}" target="_blank" rel="noopener">${T.btnClaim(f.floor)}</a>`);
    actions.push(`<a class="btn-brass" href="${REPO_URL}/blob/main/lore/CONFLICT_AND_EDIT_POLICY.md" target="_blank" rel="noopener">${T.btnPolicy}</a>`);
  }
  const actionsEl = document.getElementById('d-actions');
  actionsEl.innerHTML = actions.join('');

  const playBtn = document.getElementById('btn-link-start');
  if (playBtn) {
    playBtn.addEventListener('click', async () => {
      playSaoChime('confirm');
      try {
        await navigator.clipboard.writeText(T.playPrompt(f, pad));
        playBtn.textContent = T.btnPlayCopied;
        setTimeout(() => { playBtn.textContent = T.btnPlay; }, 2600);
      } catch {
        window.open(`${REPO_URL}/blob/main/PLAY_WITH_AI.md`, '_blank', 'noopener');
      }
    });
  }

  if (highlight3DFloor) highlight3DFloor(f.floor);
  if (scrollToAtlas) {
    document.getElementById('atlas')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

function renderElevation() {
  const container = document.getElementById('tower-elevation');
  if (!container) return;
  container.innerHTML = '';
  const desc = [...allFloors].sort((a, b) => b.floor - a.floor);
  const q = searchQuery.trim().toLowerCase();

  desc.forEach(f => {
    const matchFilter =
      activeFilter === 'all' ||
      (activeFilter === 'lit' && f.status !== 'open') ||
      (activeFilter === 'playable' && Boolean(FLOOR_DEMOS[f.floor] || f.has_demo)) ||
      (activeFilter === 'canon' && f.canon_anchor) ||
      (activeFilter === 'upper' && f.floor >= 76 && f.floor <= 99) ||
      (activeFilter === 'open' && f.status === 'open');
    const searchTarget = `${f.floor} ${f.name} ${f.name_en || ''}`.toLowerCase();
    const matchSearch = !q || searchTarget.includes(q);

    const bar = document.createElement('div');
    bar.setAttribute('role', 'listitem');
    bar.className = [
      'tier-bar',
      f.status,
      f.canon_anchor ? 'canon' : '',
      f.floor === 100 ? 'f100' : '',
      (!matchFilter || !matchSearch) ? 'dimmed' : '',
      f.floor === selectedFloorNum ? 'selected' : ''
    ].filter(Boolean).join(' ');
    const widthPct = 12 + (100 - f.floor) * 0.85;
    bar.style.width = `${widthPct.toFixed(1)}%`;
    bar.dataset.floor = f.floor;
    bar.title = `Floor ${String(f.floor).padStart(3, '0')} — ${displayFloorName(f)} (${T.statusText(f.status, f.status_label)})`;
    bar.addEventListener('click', () => {
      playSaoChime('tick');
      selectFloor(f, false);
    });
    container.appendChild(bar);
  });
}

document.querySelectorAll('.filter-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    playSaoChime('select');
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeFilter = btn.dataset.filter;
    renderElevation();
  });
});

document.getElementById('atlas-search')?.addEventListener('input', e => {
  searchQuery = e.target.value;
  renderElevation();
});

document.querySelectorAll('[data-random-demo]').forEach(btn => {
  btn.addEventListener('click', () => {
    const mode = btn.dataset.randomDemo;
    const poolSet = new Set(Object.keys(FLOOR_DEMOS).map(Number).filter(n => n !== 11));
    allFloors.forEach(f => {
      if (f.has_demo && f.demo_kind !== '2d') poolSet.add(f.floor);
    });
    const pool = [...poolSet];
    const pick = pool[Math.floor(Math.random() * pool.length)] || 1;
    const pad = String(pick).padStart(3, '0');
    const demo = FLOOR_DEMOS[pick];
    playSaoChime('confirm');
    if (mode === 'launch') {
      location.href = getDemoHref(demo, pad);
      return;
    }
    const target = allFloors.find(f => f.floor === pick);
    if (target) {
      selectFloor(target, true);
      saoVfx.showSaoToast(`RANDOM LINK START // FLOOR ${pad} · ${displayFloorName(target)}`);
    }
  });
});

/* ============================================================================
   CANON SAO FIXED-HEIGHT MASTER-DETAIL BUILDER SHOWCASE
   ============================================================================ */
let allBuilders = [];
let filteredBuilders = [];
let activeBuilderFilter = 'all';
let builderQuery = '';
let activeBuilderIdx = 0;
let carouselPaused = false;
let carouselElapsed = 0;
const CAROUSEL_MS = 6500;

function getBuilderTier(b) {
  if (b.handle.toLowerCase() === 'waterdolphinkiller') return 'founder';
  if (Array.isArray(b.la_bonuses) && b.la_bonuses.length > 0) return 'la';
  if (Array.isArray(b.floors) && b.floors.length > 0) return 'keeper';
  return 'contrib';
}

function getBuilderEmblem(tier) {
  if (tier === 'founder') return '👑';
  if (tier === 'la') return '🏆';
  if (tier === 'keeper') return '🏰';
  return '⚔️';
}

function formatFloorsBrief(floors) {
  if (!Array.isArray(floors) || !floors.length) return T.noFloorsTag;
  const tags = floors.map(n => `F${String(n).padStart(3, '0')}`);
  return tags.length <= 3 ? tags.join(' · ') : `${tags.slice(0, 3).join(' · ')} +${tags.length - 3}`;
}

function sortBuilders(list) {
  const rank = { founder: 0, la: 1, keeper: 2, contrib: 3 };
  return [...list].sort((a, b) => {
    const ta = rank[getBuilderTier(a)];
    const tb = rank[getBuilderTier(b)];
    if (ta !== tb) return ta - tb;
    const fa = (a.floors || []).length;
    const fb = (b.floors || []).length;
    if (fb !== fa) return fb - fa;
    return (b.level || 1) - (a.level || 1);
  });
}

function renderBuilderStage(b, idx, total, animate = true) {
  if (!b) return;
  const tier = getBuilderTier(b);
  const tierEl = document.getElementById('bs-tier');
  const idxEl = document.getElementById('bs-index');
  const card3d = document.getElementById('builder-card-3d');
  const cardLink = document.getElementById('builder-card-link');
  const cardImg = document.getElementById('builder-card-img');
  const quoteEl = document.getElementById('bs-quote');
  const chipsEl = document.getElementById('builder-floor-chips');
  const ghBtn = document.getElementById('btn-builder-gh');
  const copyBtn = document.getElementById('btn-copy-card');

  if (tierEl) {
    tierEl.textContent = tier === 'founder'
      ? T.tierFounder
      : (tier === 'la' ? T.tierLA(b.la_bonuses.length) : (tier === 'keeper' ? T.tierKeeper : T.tierContrib));
  }
  if (idxEl) {
    idxEl.textContent = `${String(idx + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')}`;
  }
  if (cardLink) cardLink.href = `https://github.com/${b.handle}`;
  if (ghBtn) ghBtn.href = `https://github.com/${b.handle}`;
  if (cardImg) {
    cardImg.src = `${BASE}/cards/${b.handle}.svg`;
    cardImg.alt = T.cardAlt(b.handle);
  }
  if (quoteEl) {
    const q = (b.quote || '').trim();
    quoteEl.textContent = q ? `「${q}」` : '';
  }

  if (chipsEl) {
    const floors = Array.isArray(b.floors) ? b.floors : [];
    if (!floors.length) {
      chipsEl.innerHTML = `<span class="builder-floor-chip" style="cursor:inherit;opacity:0.75;">${T.noFloorsTag}</span>`;
    } else {
      chipsEl.innerHTML = floors.map(num => {
        const pad = String(num).padStart(3, '0');
        return `<button type="button" class="builder-floor-chip" data-jump-floor="${num}">F${pad} ↗</button>`;
      }).join('');
      chipsEl.querySelectorAll('[data-jump-floor]').forEach(btn => {
        btn.addEventListener('click', () => {
          playSaoChime('confirm');
          const fNum = Number(btn.dataset.jumpFloor);
          const target = allFloors.find(fl => fl.floor === fNum);
          if (target) selectFloor(target, true);
        });
      });
    }
  }

  if (copyBtn) {
    copyBtn.textContent = T.btnCopyCard;
    copyBtn.dataset.handle = b.handle;
  }

  if (animate && card3d) {
    card3d.classList.remove('switching');
    void card3d.offsetWidth; // trigger reflow for silky glass sweep
    card3d.classList.add('switching');
  }
}

function selectBuilderByIndex(idx, { animate = true, sound = false, scrollRow = false } = {}) {
  if (!filteredBuilders.length) return;
  activeBuilderIdx = ((idx % filteredBuilders.length) + filteredBuilders.length) % filteredBuilders.length;
  carouselElapsed = 0;

  const roster = document.getElementById('builder-roster');
  if (roster) {
    const rows = roster.querySelectorAll('.builder-row');
    rows.forEach((row, i) => {
      const isAct = i === activeBuilderIdx;
      row.classList.toggle('active', isAct);
      row.setAttribute('aria-selected', isAct ? 'true' : 'false');
      if (isAct && scrollRow) {
        row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }
    });
  }

  if (sound) playSaoChime('select');
  renderBuilderStage(filteredBuilders[activeBuilderIdx], activeBuilderIdx, filteredBuilders.length, animate);
}

function renderBuilderRoster() {
  const roster = document.getElementById('builder-roster');
  if (!roster) return;

  const q = builderQuery.trim().toLowerCase();
  filteredBuilders = allBuilders.filter(b => {
    const tier = getBuilderTier(b);
    const matchTab =
      activeBuilderFilter === 'all' ||
      (activeBuilderFilter === 'founder' && tier === 'founder') ||
      (activeBuilderFilter === 'la' && tier === 'la') ||
      (activeBuilderFilter === 'keeper' && (tier === 'keeper' || tier === 'la' || tier === 'founder'));
    const floorsStr = (b.floors || []).map(n => `f${String(n).padStart(3, '0')} ${n}`).join(' ');
    const matchQ = !q || b.handle.toLowerCase().includes(q) || floorsStr.includes(q);
    return matchTab && matchQ;
  });

  if (!filteredBuilders.length) {
    roster.innerHTML = `<div class="builder-empty">${T.noBuilders}</div>`;
    return;
  }

  roster.innerHTML = filteredBuilders.map((b, i) => {
    const tier = getBuilderTier(b);
    const emblem = getBuilderEmblem(tier);
    const brief = formatFloorsBrief(b.floors);
    return `
      <button type="button" class="builder-row ${i === 0 ? 'active' : ''}" role="option" aria-selected="${i === 0 ? 'true' : 'false'}" data-bidx="${i}">
        <div class="builder-row-main">
          <span class="builder-emblem ${tier}" aria-hidden="true">${emblem}</span>
          <div class="builder-row-text">
            <div class="builder-handle">@${b.handle}</div>
            <div class="builder-sub">${brief}</div>
          </div>
        </div>
        <span class="builder-lv">LV.${String(b.level || 1).padStart(2, '0')}</span>
      </button>
    `;
  }).join('');

  roster.querySelectorAll('.builder-row').forEach(btn => {
    btn.addEventListener('click', () => {
      selectBuilderByIndex(Number(btn.dataset.bidx), { animate: true, sound: true, scrollRow: false });
    });
  });

  selectBuilderByIndex(0, { animate: false, sound: false, scrollRow: false });
}

function initBuilderShowcase(builders) {
  allBuilders = sortBuilders(builders);
  const countAll = document.getElementById('bf-count-all');
  if (countAll) countAll.textContent = String(allBuilders.length);

  document.querySelectorAll('.sao-bfilter').forEach(btn => {
    btn.addEventListener('click', () => {
      playSaoChime('select');
      document.querySelectorAll('.sao-bfilter').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeBuilderFilter = btn.dataset.bfilter;
      renderBuilderRoster();
    });
  });

  document.getElementById('builder-search')?.addEventListener('input', e => {
    builderQuery = e.target.value;
    renderBuilderRoster();
  });

  document.getElementById('btn-builder-prev')?.addEventListener('click', () => {
    selectBuilderByIndex(activeBuilderIdx - 1, { animate: true, sound: true, scrollRow: true });
  });
  document.getElementById('btn-builder-next')?.addEventListener('click', () => {
    selectBuilderByIndex(activeBuilderIdx + 1, { animate: true, sound: true, scrollRow: true });
  });

  const copyBtn = document.getElementById('btn-copy-card');
  copyBtn?.addEventListener('click', async () => {
    const handle = copyBtn.dataset.handle || 'waterdolphinkiller';
    const md = `[![SAO 100 Floors Builder Card](${PAGES_URL}/cards/${handle}.svg)](${PAGES_URL}/)`;
    playSaoChime('confirm');
    try {
      await navigator.clipboard.writeText(md);
      copyBtn.textContent = T.btnCopiedCard;
      setTimeout(() => { copyBtn.textContent = T.btnCopyCard; }, 2400);
    } catch {}
  });

  // Subtle 3D Holographic Mouse Tilt on Card Stage
  const card3d = document.getElementById('builder-card-3d');
  if (card3d) {
    card3d.addEventListener('pointermove', (e) => {
      const r = card3d.getBoundingClientRect();
      const nx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      const ny = ((e.clientY - r.top) / r.height - 0.5) * 2;
      card3d.style.transform = `perspective(900px) rotateY(${(nx * 4.5).toFixed(2)}deg) rotateX(${(-ny * 3.5).toFixed(2)}deg)`;
    });
    card3d.addEventListener('pointerleave', () => {
      card3d.style.transform = '';
    });
  }

  // Pause auto-carousel cleanly while hovering or interacting with the Monument Panel
  const panel = document.getElementById('monument-panel');
  if (panel) {
    panel.addEventListener('mouseenter', () => { carouselPaused = true; });
    panel.addEventListener('mouseleave', () => { carouselPaused = false; });
    panel.addEventListener('focusin', () => { carouselPaused = true; });
    panel.addEventListener('focusout', () => { carouselPaused = false; });
  }

  renderBuilderRoster();

  // Gentle auto-carousel loop (6.5s per builder, pauses on hover/focus)
  const progBar = document.getElementById('builder-progress-bar');
  let lastTick = performance.now();
  function tickCarousel(now) {
    const dt = Math.min(100, now - lastTick);
    lastTick = now;
    if (!carouselPaused && filteredBuilders.length > 1) {
      carouselElapsed += dt;
      if (progBar) progBar.style.width = `${Math.min(100, (carouselElapsed / CAROUSEL_MS) * 100)}%`;
      if (carouselElapsed >= CAROUSEL_MS) {
        selectBuilderByIndex(activeBuilderIdx + 1, { animate: true, sound: false, scrollRow: false });
      }
    }
    requestAnimationFrame(tickCarousel);
  }
  requestAnimationFrame(tickCarousel);
}

/* ============================================================================
   BOOTSTRAP
   ============================================================================ */
async function bootstrap() {
  try {
    const [floorsRes, buildersRes] = await Promise.all([
      fetch(`${BASE}/floors-data.json`),
      fetch(`${BASE}/builders.json`)
    ]);
    allFloors = await floorsRes.json();
    const builders = await buildersRes.json();

    const litCount = allFloors.filter(f => f.status !== 'open').length;
    const openUpper = allFloors.filter(f => f.floor >= 76 && f.floor <= 99 && f.status === 'open').length;

    const elLit = document.getElementById('hero-lit');
    const elUp = document.getElementById('hero-upper');
    const elB = document.getElementById('hero-builders');
    if (elLit) elLit.textContent = `${String(litCount).padStart(2, '0')} / 100`;
    if (elUp) elUp.textContent = `${openUpper}`;
    if (elB) elB.textContent = `${String(builders.length).padStart(2, '0')}`;

    initBuilderShowcase(builders);
    renderElevation();
    const initialFloor = Number(new URLSearchParams(location.search).get('floor')) || 1;
    selectFloor(allFloors.find(f => f.floor === initialFloor) || allFloors[0], false);

    const tCode = document.getElementById('t-code');
    const tName = document.getElementById('t-name');
    const tBox = document.getElementById('scene-telemetry');
    highlight3DFloor = mountAincradScene({
      canvas: document.getElementById('aincrad-canvas'),
      basePath: BASE,
      floorsData: allFloors,
      onHoverFloor: (info) => {
        if (tCode) tCode.textContent = `FLOOR ${String(info.floor).padStart(3, '0')} · Ø ${info.diameter_km.toFixed(2)} KM`;
        if (tName) tName.textContent = displayFloorName(info);
        if (tBox) tBox.classList.toggle('ruby-mode', info.floor === 100);
      },
      onSelectFloor: (info) => {
        playSaoChime('select');
        saoVfx.showSaoToast(`FLOOR ${String(info.floor).padStart(3, '0')} // ${displayFloorName(info)}`, info.floor === 100);
        selectFloor(info, true);
      }
    });
  } catch (err) {
    console.error('Failed to bootstrap Aincrad observatory:', err);
  }
}

bootstrap();
