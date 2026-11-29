#!/usr/bin/env node
if (process.argv.slice(2).includes('--help')) console.log('yhwh-sinammon — Open the Sinammon GTK shell\n\nUsage: yhwh-sinammon [PATH]');
else require('./gtk/cli.cjs').main().catch(error => { console.error('sinammon: ' + error.message); process.exitCode = 1; });
