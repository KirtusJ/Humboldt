#!/usr/bin/env python3
"""`humboldt mcp` under the official MCP client.

usage: pip install mcp, then tests/mcp_client.py HUMBOLDT"""
import asyncio, os, sys
from mcp import Client, StdioServerParameters
H = os.path.abspath(sys.argv[1]); P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/programs/'
async def main():
    async with Client(StdioServerParameters(command=H, args=['mcp', P + 'words.hb', P + 'rows.hb', P + 'limit.hb'])) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
        assert set(tools) == {'table', 'run', 'make', 'show', 'words', 'rows', 'limit'}, tools
        assert 'Counts the words' in tools['words'].description
        n = 0
        async def ask(tool, bad=False, **a):
            nonlocal n; n += 1; r = await c.call_tool(tool, a); assert bool(r.is_error) == bad, r; return r.content[0].text
        assert '# Humboldt in one page' in await ask('table')
        assert await ask('run', program='fn main(a) { return len(a) }', input='penguin') == '7'
        assert await ask('run', program='fn main(a) { put(a, a) }', input='é "q"\n\\ \t🐧') == 'é "q"\n\\ \t🐧' * 2
        assert await ask('run', program='fn main(a) { return a }', input_hex='00ff80') == 'in hexadecimal: 00ff80'
        assert await ask('run', program='4842303200000001811011ff', input='abc') == '3'
        assert (await ask('make', program='fn main(a) { return len(a) }')).startswith('4842303200000001811011ff\n12 bytes')
        assert 'no steps left' in await ask('run', bad=True, program='fn main() { loop { } }', steps=1000)
        assert 'line 2' in await ask('run', bad=True, program='fn main(a) {\n return a[9] }', input='x')
        assert (await ask('run', bad=True, program='fn main(a) {\n retrun 1 }')).startswith('line 2')
        assert 'not allowed time' in await ask('run', bad=True, program='fn main() { return time() }')
        assert 'len r1 r0' in await ask('show', program='4842303200000001811011ff')
        assert await ask('words', input='café 🐧 "x"  y') == '4'
        assert await ask('words', input=' '.join('w' * 200000)) == '200000'
        assert await ask('rows', input='a,"b\nc"\nd') == '2'
        assert await ask('limit', input='10') == 'in hexadecimal: 83ff0b19c0f7d8c3'
        try: await ask('nothing')
        except Exception as e: assert 'nothing' in str(e)
        else: sys.exit('an unknown tool was accepted')
        print('protocol', c.protocol_version, '-', len(tools), 'tools,', n, 'calls as expected')
asyncio.run(main())
