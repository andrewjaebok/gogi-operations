"""Run with Python 3.11+ and websockets 14+. Hourly UTC files, no credentials."""
import asyncio
import datetime as dt
import json
import pathlib
import time
from websockets.asyncio.client import connect

async def main():
    folder = pathlib.Path(__file__).resolve().parent / 'recordings'
    folder.mkdir(exist_ok=True)
    async for ws in connect('wss://ws.kraken.com/v2', ping_interval=15):
        try:
            await ws.send(json.dumps(dict(method='subscribe', params=dict(channel='trade', symbol=['SOL/USD'],snapshot=False))))
            print('Recording SOL/USD to', folder, flush=True)
            while True:
                msg = json.loads(await asyncio.wait_for(ws.recv(), 15))
                if msg.get('error'):
                    raise RuntimeError(msg['error'])
                if msg.get('channel') != 'trade' or msg.get('type') != 'update':
                    continue
                t = time.time_ns() // 1000000
                name = dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).strftime('SOL-%Y%m%d-%H.jsonl')
                with (folder / name).open('a',encoding='utf8') as f:
                    for d in msg['data']:
                        print(json.dumps(dict(t=t,p=d['price'],q=d['qty'],s=1 if d['side']=='buy' else -1)), file=f)
        except (TimeoutError,ConnectionError,EOFError,websockets.exceptions.ConnectionClosed) as err:
            print('Feed interrupted',err,flush=True)
            await asyncio.sleep(3)
if __name__ == '__main__':
    import websockets.exceptions
    asyncio.run(main())
