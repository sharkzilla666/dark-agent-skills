#!/usr/bin/env node
// Reviewed adapter for an already-installed official Solidity 0.8.28 WASM build.
// Does not download code, resolve imports, execute author scripts or read wallets.
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const expected = '72ef580a6ec5943130028e5294313f24e9435520acc89f8c9dbfd0139d9ae146';
const compilerPath = process.env.LAB_SOLJSON;
if (!compilerPath || crypto.createHash('sha256').update(fs.readFileSync(compilerPath)).digest('hex') !== expected) {
  throw new Error('Set LAB_SOLJSON to the checksum-matching official Solidity 0.8.28 soljson file.');
}
const solc = require(path.resolve(compilerPath));
const version = solc.cwrap('solidity_version', 'string', [])();
if (version !== '0.8.28+commit.7893614a.Emscripten.clang') throw new Error('Unexpected compiler version');
const args = process.argv.slice(2);
if (args.length === 1 && args[0] === '--version') {
  process.stdout.write('solc, the solidity compiler commandline interface\nVersion: ' + version + '\n');
} else {
  let standard = false;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--standard-json') standard = true;
    else if (['--base-path', '--allow-paths', '--include-path'].includes(args[i]) && i + 1 < args.length) i++;
    else throw new Error('Only standard JSON compilation is supported');
  }
  if (!standard) throw new Error('Missing --standard-json');
  let input = '';
  process.stdin.setEncoding('utf8');
  process.stdin.on('data', chunk => {
    input += chunk;
    if (Buffer.byteLength(input) > 16 * 1024 * 1024) throw new Error('Compiler input exceeds 16 MiB');
  });
  process.stdin.on('end', () => {
    const parsed = JSON.parse(input);
    if (!parsed.sources || Object.values(parsed.sources).some(s => typeof s.content !== 'string' || s.urls)) {
      throw new Error('Every source must be inline; import callbacks are disabled');
    }
    const compile = solc.cwrap('solidity_compile', 'string', ['string', 'number', 'number']);
    process.stdout.write(compile(input, 0, 0) + '\n');
  });
}
