const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const HERE = __dirname;
const QUEUE_FILE = path.join(HERE, "dm_queue.json");
const SENT_FILE = path.join(HERE, "sent_dms.json");
// El proyecto tuvo dos emisores de Instagram. El historial anterior también
// bloquea un perfil: es mejor omitir un DM que contactar dos veces.
const LEGACY_SENT_FILE = path.resolve(HERE, "../../SISTEMA_CIERRE/enviados_instagram.json");
const PROFILE_DIR = path.join(HERE, ".ig_profile");
const LOG_FILE = path.join(HERE, "instagram_sender.log");

const DEFAULT_MIN_DELAY_MS = Number(process.env.IG_MIN_DELAY_MS || 65000);
const DEFAULT_MAX_DELAY_MS = Number(process.env.IG_MAX_DELAY_MS || 160000);
const TYPE_DELAY_MS = Number(process.env.IG_TYPE_DELAY_MS || 35);

function log(message) {
  const line = `${new Date().toISOString()} ${message}`;
  console.log(message);
  fs.appendFileSync(LOG_FILE, line + "\n", "utf8");
}

function readJson(file, fallback) {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8"));
  } catch {
    return fallback;
  }
}

function writeJsonAtomic(file, data) {
  const tmp = `${file}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2), "utf8");
  fs.renameSync(tmp, file);
}

function parseArgs(argv) {
  const args = {
    max: null,
    dry: false,
    login: false,
    headless: String(process.env.IG_HEADLESS || "1").trim() !== "0",
  };
  for (const arg of argv) {
    if (arg === "--dry") args.dry = true;
    else if (arg === "--login") args.login = true;
    else if (arg === "--headless") args.headless = true;
    else if (arg === "--visible") args.headless = false;
    else if (/^\d+$/.test(arg)) args.max = Number(arg);
  }
  return args;
}

function normalizeQueue(raw) {
  if (!Array.isArray(raw)) return [];
  const seen = new Set();
  const clean = [];
  for (const item of raw) {
    const username = String(item.username || item.user || item.handle || "")
      .trim()
      .replace(/^@/, "")
      .toLowerCase();
    const message = String(item.message || item.text || "").trim();
    const messageEngine = String(item.message_engine || item.messageEngine || "").trim();
    if (!username || !message || seen.has(username)) continue;
    if (!/^[a-z0-9._]{1,30}$/i.test(username)) continue;
    if (!/^(gemini:|fallback:composed-)/i.test(messageEngine)) continue;
    if (!messageIsApproved(message)) continue;
    seen.add(username);
    clean.push({ username, message, message_engine: messageEngine });
  }
  return clean;
}

function messageIsApproved(message) {
  const text = String(message || "");
  const normalized = text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const banned = [
    /horario|opening hours|horas de abertura|aberto ao domingo|ficha publica/,
    /observe\s*:/,
    /creamos automatizacion|criamos automacao|we create automation/,
    /una pregunta\s*:/,
    /idea breve aplicada|ideia breve aplicada/,
  ];
  const questionCount = (text.match(/[?]/g) || []).length;
  return text.length >= 100 && text.length <= 650 && questionCount === 1
    && !banned.some((pattern) => pattern.test(normalized));
}

function sentMap() {
  const data = readJson(SENT_FILE, { enviados: {} });
  data.enviados = data.enviados || {};
  const legacy = readJson(LEGACY_SENT_FILE, { enviados: {} });
  const legacySent = legacy.enviados || legacy || {};
  for (const [rawUsername, record] of Object.entries(legacySent)) {
    const username = String(rawUsername || "").trim().replace(/^@/, "").toLowerCase();
    if (!username || data.enviados[username]) continue;
    data.enviados[username] = {
      fecha: record?.fecha || "historical",
      status: "blocked_historical_outreach",
      source: "enviados_instagram.json",
    };
  }
  return data;
}

async function waitHumanDelay(index, total) {
  if (index >= total - 1) return;
  const span = Math.max(1000, DEFAULT_MAX_DELAY_MS - DEFAULT_MIN_DELAY_MS);
  const ms = DEFAULT_MIN_DELAY_MS + Math.floor(Math.random() * span);
  log(`Pausa segura ${Math.round(ms / 1000)}s antes del siguiente DM...`);
  await new Promise((resolve) => setTimeout(resolve, ms));
}

async function dismissDialogs(page) {
  const labels = [
    "Not Now",
    "Ahora no",
    "Ahora mismo no",
    "Cancelar",
    "Cancel",
    "Allow all cookies",
    "Permitir todas las cookies",
    "Aceptar todas",
  ];
  for (const label of labels) {
    try {
      const button = page.getByRole("button", { name: new RegExp(label, "i") }).first();
      if (await button.isVisible({ timeout: 1200 })) await button.click({ timeout: 1500 });
    } catch {}
  }
}

async function ensureLoggedIn(page) {
  await page.goto("https://www.instagram.com/direct/inbox/", {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await dismissDialogs(page);
  const url = page.url();
  if (/accounts\/login/i.test(url)) {
    throw new Error("instagram_session_missing: ejecuta npm run login y entra a Instagram primero");
  }
}

async function findComposer(page) {
  const selectors = [
    'div[contenteditable="true"][role="textbox"]',
    'div[contenteditable="true"]',
    'textarea',
  ];
  for (const selector of selectors) {
    try {
      const loc = page.locator(selector).last();
      await loc.waitFor({ state: "visible", timeout: 12000 });
      return loc;
    } catch {}
  }
  throw new Error("composer_not_found");
}

async function hasPriorOutreach(page) {
  const text = await page.evaluate(() => document.body?.innerText || "");
  return /astronexo|asteroides|alex|presen[çc]a digital|presencia digital|pre-visual|preview|ideia curta|idea breve|automatizaci[oó]n|automa[çc][aã]o|landing|seo local|marca[cç][aã]o|reservas/i.test(text);
}

async function openConversation(page, username) {
  await page.goto(`https://www.instagram.com/${encodeURIComponent(username)}/`, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await dismissDialogs(page);
  await page.waitForTimeout(2500);
  const messageButtons = [
    page.getByRole("button", { name: /message|mensaje|mensagem|enviar mensaje|enviar mensagem|send message/i }).first(),
    page.locator('div[role="button"]').filter({ hasText: /message|mensaje|mensagem|enviar mensaje|enviar mensagem|send message/i }).first(),
    page.locator('a, button').filter({ hasText: /^(message|mensaje|mensagem)$/i }).first(),
    page.locator('a[href*="/direct/"]').first(),
  ];
  for (const button of messageButtons) {
    try {
      if (await button.isVisible({ timeout: 2500 })) {
        await button.click({ timeout: 8000 });
        await page.waitForTimeout(3000);
        return await findComposer(page);
      }
    } catch {}
  }
  return await findComposer(page);
}

async function sendOne(page, item) {
  const composer = await openConversation(page, item.username);
  if (/accounts\/login/i.test(page.url())) {
    throw new Error("instagram_session_missing");
  }
  if (await hasPriorOutreach(page)) {
    return { skipped: true, reason: "already_contacted_thread" };
  }
  await composer.click({ timeout: 10000 });
  await page.keyboard.type(item.message, { delay: TYPE_DELAY_MS });
  await page.keyboard.press("Enter");
  await page.waitForTimeout(2500);
  return { skipped: false };
}

async function loginOnly() {
  fs.mkdirSync(PROFILE_DIR, { recursive: true });
  const context = await chromium.launchPersistentContext(PROFILE_DIR, {
    headless: false,
    viewport: { width: 1280, height: 900 },
  });
  const page = context.pages()[0] || (await context.newPage());
  await page.goto("https://www.instagram.com/accounts/login/", {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  log("Login abierto. Inicia sesión en Instagram y cierra esta ventana cuando termine.");
  await page.waitForTimeout(10 * 60 * 1000);
  await context.close();
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.login) {
    await loginOnly();
    return;
  }

  const queue = normalizeQueue(readJson(QUEUE_FILE, []));
  const sent = sentMap();
  const pending = queue.filter((item) => !sent.enviados[item.username]);
  const max = Math.max(0, args.max || pending.length);
  const batch = pending.slice(0, max);

  if (!batch.length) {
    log("Instagram: no hay DMs pendientes.");
    return;
  }

  if (args.dry) {
    for (const item of batch) {
      log(`[DRY] @${item.username}: ${item.message.slice(0, 160)}`);
    }
    log(`Instagram dry-run OK: ${batch.length} preparados, 0 enviados.`);
    return;
  }

  fs.mkdirSync(PROFILE_DIR, { recursive: true });
  const context = await chromium.launchPersistentContext(PROFILE_DIR, {
    headless: args.headless,
    viewport: { width: 1280, height: 900 },
  });
  const page = context.pages()[0] || (await context.newPage());

  let ok = 0;
  let skipped = 0;
  let failed = 0;
  try {
    await ensureLoggedIn(page);
    for (let i = 0; i < batch.length; i += 1) {
      const item = batch[i];
      try {
        const result = await sendOne(page, item);
        if (result.skipped) {
          skipped += 1;
          sent.enviados[item.username] = {
            fecha: new Date().toISOString().slice(0, 10),
            timestamp: new Date().toISOString(),
            message: item.message,
            status: "skipped_existing_thread",
            reason: result.reason,
          };
          writeJsonAtomic(SENT_FILE, sent);
          log(`DM omitido @${item.username}: chat ya contactado`);
        } else {
          sent.enviados[item.username] = {
            fecha: new Date().toISOString().slice(0, 10),
            timestamp: new Date().toISOString(),
            message: item.message,
            status: "sent",
          };
          writeJsonAtomic(SENT_FILE, sent);
          ok += 1;
          log(`DM enviado @${item.username}`);
        }
      } catch (error) {
        failed += 1;
        const detail = String(error.message || error);
        if (/composer_not_found/i.test(detail)) {
          sent.enviados[item.username] = {
            fecha: new Date().toISOString().slice(0, 10),
            timestamp: new Date().toISOString(),
            status: "unreachable_no_composer",
            reason: "profile_has_no_message_composer",
          };
          writeJsonAtomic(SENT_FILE, sent);
        }
        log(`DM fallido @${item.username}: ${detail.slice(0, 160)}`);
        if (/session_missing|login/i.test(detail)) break;
      }
      await waitHumanDelay(i, batch.length);
    }
  } finally {
    await context.close();
  }

  log(`Instagram terminado: ${ok} enviados, ${skipped} omitidos, ${failed} fallidos, ${batch.length} intentados.`);
  if (failed > 0) process.exitCode = 2;
}

main().catch((error) => {
  log(`Instagram error fatal: ${String(error.message || error).slice(0, 240)}`);
  process.exit(1);
});
