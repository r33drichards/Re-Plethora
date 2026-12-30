"""Read the two block entities at the dock from a Java 1.21.1 saved Anvil chunk."""
from pathlib import Path
import io,json,struct,sys,zlib
root=Path(sys.argv[1] if len(sys.argv)>1 else "server/world")
with (root/'region/r.0.0.mca').open('rb') as file:
    offset=int.from_bytes(file.read(3),'big') * 4096
    assert offset>=8192
    file.seek(offset)
    length,compression=struct.unpack('>IB',file.read(5))
    assert compression==2
    stream=io.BytesIO(zlib.decompress(file.read(length-1)))
def read(fmt):
    return struct.unpack('>'+fmt,stream.read(struct.calcsize('>'+fmt)))[0]
def string():
    return stream.read(read('H')).decode('utf8')
def payload(tag):
    if 1<=tag<=6:return read("bhiqfd"[tag-1])
    if tag==8:return string()
    if tag==9:
        kind=read('B')
        return [payload(kind) for i in range(read('i'))]
    if tag==10:
        result={}
        while kind:=read('B'):
            key=string()
            result[key]=payload(kind)
        return result
    if tag in (7,11,12):
        stream.seek(read('i')*{7:1,11:4,12:8}[tag],1)
        return None
    raise ValueError(tag)
assert read('B')==10
string()
chunk=payload(10)
assert (chunk['xPos'],chunk['zPos'])==(0,0)
dock={b['id']:b for b in chunk['block_entities'] if b['x']==b['z']==0 and b['y'] in (65,66)}
assert len(dock)==2
chest=dock['minecraft:chest']
turtle=dock['computercraft:turtle_advanced']
assert turtle['ComputerId']==42 and not turtle.get('Items')
contents={i['id']:i['count'] for i in chest['Items']}
if len(sys.argv)>2:
    final=json.loads(Path(sys.argv[2]).read_text().strip().splitlines()[-1])
    assert contents==final['items']
print(json.dumps({'chunk':[0,0],'DataVersion':chunk['DataVersion'],'contents':contents,'block_entities':dock},indent=2))
