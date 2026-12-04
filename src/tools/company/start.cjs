const { launchGUI } = require("../../lib/installation.cjs");
const path = require("node:path");
const env = { ...process.env };
// Codex and other Electron hosts may set this for their own Node children.
delete env.ELECTRON_RUN_AS_NODE;
launchGUI(
  require("../../lib/electron.cjs")(),
  [path.join(__dirname, "../../company"), ...process.argv.slice(2)],
  { env },
).then(status => { process.exitCode = status; }).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
