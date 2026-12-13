"""Read-only Quicknode HyperCore raw frame recorder. Does not place orders."""
import os, json, sys, time, asyncio
from websockets.asyncio.client import connect
SUB={"jsonrpc":"2.0","id":1,"method":"hl_subscribe","params":{"streamType":"trades","filters":{"coin":["BTC","ETH"],"liquidation":["*"]}}}
async def capture(uri,out):
 async with connect(uri,open_timeout=15,ping_interval=20,max_size=16*1024*1024) as ws:
  await ws.send(json.dumps(SUB))
  async for raw in ws:
   received=time.time_ns()
   msg=json.loads(raw)
   if isinstance(msg,dict) and "error" in msg:raise ValueError("Subscription rejected")
   print(json.dumps(dict(received_ns=received,frame=msg)),file=out,flush=True)
   if isinstance(msg,dict) and msg.get("id")==1:print("Subscription acknowledged",file=sys.stderr)
async def main():
 uri=os.environ.get("QUICKNODE_HL_WSS","")
 if not uri.startswith("wss://"):sys.exit("Set QUICKNODE_HL_WSS to a Quicknode HyperCore streaming WebSocket URL.")
 with open("liquidations.jsonl","a",encoding="utf-8") as out:
  while True:
   try:await capture(uri,out)
   except ValueError:sys.exit("Invalid response or rejected subscription. Check provider settings.")
   except Exception as e:print("Stream interrupted:",type(e).__name__,file=sys.stderr)
   print(json.dumps(dict(disconnected_ns=time.time_ns())),file=out,flush=True)
   await asyncio.sleep(5)
if __name__=='__main__':asyncio.run(main())
