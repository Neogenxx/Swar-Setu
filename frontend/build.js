// Writes config.js, which tells the page where the back-end API is.
// The address comes from the BACKEND_URL setting: on the host (Vercel, Netlify, ...), a project environment
// variable; locally, frontend/.env (copy .env.example). No dependencies. Run: node build.js
'use strict';
const fs = require('fs');
const path = require('path');

function fromEnvFile() {
  const file = path.join(__dirname, '.env');
  if (!fs.existsSync(file)) return '';
  const line = fs.readFileSync(file, 'utf8').split(/\r?\n/).find((l) => /^\s*BACKEND_URL\s*=/.test(l));
  return line ? line.slice(line.indexOf('=') + 1).trim().replace(/^["']|["']$/g, '') : '';
}

const url = (process.env.BACKEND_URL || fromEnvFile()).trim().replace(/\/+$/, '');
if (!url) {
  console.error('BACKEND_URL is empty: set it in frontend/.env, or in the host\'s environment variables.');
  process.exit(1);
}
if (!/^https?:\/\//.test(url)) {
  console.error('BACKEND_URL must start with http:// or https:// (got "' + url + '").');
  process.exit(1);
}
fs.writeFileSync(
  path.join(__dirname, 'config.js'),
  '// Written by build.js from BACKEND_URL. Do not edit or commit.\nwindow.BACKEND_URL = ' + JSON.stringify(url) + ';\n'
);
console.log('config.js written: BACKEND_URL = ' + url);
