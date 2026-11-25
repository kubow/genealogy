// Runs app/static/static_api.js under Node for scripts/check_static_api.py.
// Reads a JSON list of request URLs on stdin, prints {url: payload} on stdout.
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.resolve(__dirname, "..");
const dataFiles = JSON.parse(process.argv[2] || '["genealogy.json"]');
const context = {
  window: { GENEALOGY_STATIC: { dataFiles } },
  URL,
  fetch: async (url) => {
    const file = decodeURIComponent(String(url).replace(/^\.\/data\//, ""));
    const text = fs.readFileSync(path.join(root, "data", file), "utf8");
    return { ok: true, json: async () => JSON.parse(text) };
  },
};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(root, "app", "static", "static_api.js"), "utf8"), context);

(async () => {
  const urls = JSON.parse(fs.readFileSync(0, "utf8"));
  const out = {};
  for (const url of urls) {
    const { response, payload } = await context.window.GenealogyStaticApi.handle(new URL(url, "http://static.local"));
    out[url] = { status: response.status, payload };
  }
  process.stdout.write(JSON.stringify(out));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
