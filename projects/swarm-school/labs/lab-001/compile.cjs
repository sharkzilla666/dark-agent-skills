// Explicit standard-JSON compilation only. No import callbacks or network requests.
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const [compilerFile, inputFile, outputFile] = process.argv.slice(2);
if (!compilerFile || !inputFile || !outputFile) {
  throw new Error('Usage: node compile.cjs SOLJSON_PATH INPUT_JSON OUTPUT_JSON');
}
const expected = '72ef580a6ec5943130028e5294313f24e9435520acc89f8c9dbfd0139d9ae146';
const actual = crypto.createHash('sha256').update(fs.readFileSync(compilerFile)).digest('hex');
if (actual !== expected) throw new Error('Solidity compiler checksum mismatch');
const solc = require(path.resolve(compilerFile));
const version = solc.cwrap('solidity_version', 'string', [])();
if (version !== '0.8.28+commit.7893614a.Emscripten.clang') throw new Error('Unexpected compiler version');
const compile = solc.cwrap('solidity_compile', 'string', ['string', 'number', 'number']);
const output = compile(fs.readFileSync(inputFile, 'utf8'), 0, 0);
fs.writeFileSync(outputFile, output + '\n', {flag: 'wx'});
const result = JSON.parse(output);
const errors = (result.errors || []).filter(e => e.severity === 'error');
console.log(JSON.stringify({version, errors: errors.length,
  warnings: (result.errors || []).filter(e => e.severity === 'warning').length,
  contracts: Object.values(result.contracts || {}).reduce((n, v) => n + Object.keys(v).length, 0)}));
for (const error of errors) console.error(error.formattedMessage);
process.exitCode = errors.length ? 1 : 0;
