"""Pure palette format/merge tests against the exact shipped JS helpers."""
import shutil
import subprocess
import unittest

from anime_engine.artist_painter_ui import PALETTE_CORE, SCRIPT, page

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "Node is required for pure palette JavaScript tests")
class PaletteCoreTests(unittest.TestCase):
    def js(self, code):
        result = subprocess.run([NODE, "-e", 'const assert=require("node:assert/strict");\n' + PALETTE_CORE + "\n" + code],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_exact_rgb_order_and_roundtrip(self):
        self.js(r'''
const colors=["#123aBC","#002244","#ffffff","#000000"];
const expected=["#123abc","#002244","#ffffff","#000000"];
const text=encodePalette(colors);const bytes=new TextEncoder().encode(text);
assert.deepEqual(JSON.parse(text),{format:"animei-palette-v1",colors:expected});
assert.deepEqual(parsePalette(bytes),expected);
assert.deepEqual(parsePalette(new Uint8Array([239,187,191,...bytes])),expected);
assert.deepEqual(colors,["#123aBC","#002244","#ffffff","#000000"]);
assert.equal(paletteForeground("#000000"),"#ffffff");
assert.equal(paletteForeground("#ffffff"),"#000000");
''')

    def test_merge_deduplicates_without_mutating_source(self):
        self.js(r'''
const current=["#001122","#abcdef"],incoming=["#ABCDEF","#ffffff"];
assert.deepEqual(mergePalette(current,incoming),["#001122","#abcdef","#ffffff"]);
assert.deepEqual(current,["#001122","#abcdef"]);
assert.deepEqual(incoming,["#ABCDEF","#ffffff"]);
assert.deepEqual(mergePalette(current,[]),current);
assert.notEqual(mergePalette(current,[]),current);
''')

    def test_limits_and_atomic_rejection(self):
        self.js(r'''
const current=Array.from({length:12},(_,i)=>"#"+i.toString(16).padStart(6,"0"));
assert.equal(mergePalette(current,["#00000a"]).length,12);
assert.throws(()=>mergePalette(current,["#ffffff"]),/exceed/);
assert.equal(current.length,12);assert.equal(current[11],"#00000b");
assert.throws(()=>paletteList([...current,"#ffffff"]),/at most/);
assert.throws(()=>parsePalette(new Uint8Array(2049)),/2 KiB/);
assert.throws(()=>parsePalette(new Uint8Array()),/2 KiB/);
''')

    def test_reject_malformed_and_non_rgb_code(self):
        self.js(r'''
const enc=s=>new TextEncoder().encode(s);
for(const value of ["#fff","#ffffffff","red","url(https://example.invalid)",
  "#12345g","<script>"," #001122",42,null,{},[]])
  assert.throws(()=>paletteColor(value),/six-digit/);
for(const value of [null,[],{},{"format":"animei-palette-v2","colors":[]},
  {"format":"animei-palette-v1","colors":[],"unexpected":"x"},
  {"format":"animei-palette-v1","colors":"#abcdef"},
  {"format":"animei-palette-v1","colors":["#abcdef","#ABCDEF"]},
  {"format":"animei-palette-v1","colors":["<script>"]}])
  assert.throws(()=>parsePalette(enc(JSON.stringify(value))));
assert.throws(()=>parsePalette(enc("{")),/Invalid UTF-8/);
assert.throws(()=>parsePalette(new Uint8Array([0xff,0xfe])),/Invalid UTF-8/);
''')

    def test_exact_helpers_in_hashed_offline_page(self):
        self.assertIn(PALETTE_CORE, SCRIPT)
        out=page({})
        self.assertIn('id="palette-11"', out)
        self.assertIn('id="palette-load"', out)
        self.assertIn("connect-src &#x27;none&#x27;", out)
        self.assertNotIn("localStorage", SCRIPT)
        self.assertNotIn("innerHTML",SCRIPT)
        result=subprocess.run([NODE,"--check","-"],input=SCRIPT,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
