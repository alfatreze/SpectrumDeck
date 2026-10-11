"""Indexed/coverage renderer oracle. No FPGA, SRAM or scanout timing claim."""
from collections import deque
import hashlib
import json
from pathlib import Path
from PIL import Image
import font_atlas
import catalog

ROOT=Path(__file__).resolve().parents[1]
WIDTH,HEIGHT=320,240

def check(condition,message):
    if not condition:raise ValueError(message)

class Renderer:
    def __init__(self):
        self.front=bytearray(WIDTH*HEIGHT);self.back=bytearray(WIDTH*HEIGHT)
        self.front_coverage=bytearray(WIDTH*HEIGHT//8);self.back_coverage=bytearray(WIDTH*HEIGHT//8)
        self.palette=[(0,0,0)]*256;self.back_palette=list(self.palette)
        self.clip=(0,0,WIDTH,HEIGHT);self.queue=deque();self.pending=False;self.frames=0

    def submit(self,operation,**args):
        check(not self.pending,'frame pending');check(len(self.queue)<32,'queue full')
        check(operation in ('clip','fill','clear','blit','text','palette'),'command')
        # Validate and copy at admission; caller mutations cannot change queued data.
        if operation in ('clip','fill','clear','blit'):
            check(set(args)==({'x','y','w','h','pixels'} if operation=='blit' else {'x','y','w','h','color'} if operation=='fill' else {'x','y','w','h'}),'rectangle fields')
            for key in ('x','y','w','h'):check(type(args[key]) is int and -32768<=args[key]<=32767,'coordinate')
            check(args['w']>=0 and args['h']>=0,'negative extent')
        if operation=='fill':check(type(args['color']) is int and 0<=args['color']<256,'color')
        if operation=='blit':
            check(args['w']*args['h']<=8320 and len(args['pixels'])==args['w']*args['h'],'blit length')
            args['pixels']=bytes(args['pixels'])
        if operation=='text':
            check(set(args)=={'x','baseline','text','font','color'},'text fields')
            check(type(args['x']) is int and type(args['baseline']) is int and -32768<=args['x']<=32767 and -32768<=args['baseline']<=32767,'text coordinate')
            check(isinstance(args['text'],str) and len(args['text'].encode())<=255 and '\0' not in args['text'],'text bound')
            check(type(args['color']) is int and 0<=args['color']<256,'color')
            args['font']=font_atlas.decode(bytes(args['font']))
        if operation=='palette':
            check(set(args)=={'colors'} and len(args['colors'])==256,'palette length')
            args['colors']=[tuple(color) for color in args['colors']]
            check(all(len(color)==3 and all(type(c) is int and 0<=c<256 for c in color) for color in args['colors']),'palette RGB')
        self.queue.append((operation,args))

    def _pixel(self,x,y,color,covered=True):
        cx,cy,cw,ch=self.clip
        if not (0<=x<WIDTH and 0<=y<HEIGHT and cx<=x<cx+cw and cy<=y<cy+ch):return
        offset=y*WIDTH+x;mask=1<<(offset&7)
        if covered:self.back[offset]=color;self.back_coverage[offset//8]|=mask
        else:self.back_coverage[offset//8]&=255^mask

    def drain(self,budget=1):
        check(type(budget) is int and budget>=0,'command budget')
        for _ in range(min(budget,len(self.queue))):
            operation,args=self.queue.popleft()
            if operation=='palette':self.back_palette=args['colors'];continue
            if operation=='clip':
                x,y,w,h=(args[k] for k in ('x','y','w','h'));left=max(0,x);top=max(0,y)
                self.clip=(left,top,max(0,min(WIDTH,x+w)-left),max(0,min(HEIGHT,y+h)-top));continue
            if operation=='text':
                x=args['x'];font=args['font']
                for char in args['text']:
                    bitmap,advance,bx,by=font['glyphs'].get(ord(char),font['glyphs'][0xfffd])
                    for gy in range(bitmap.height):
                        for gx in range(bitmap.width):
                            if bitmap.getpixel((gx,gy)):self._pixel(x+bx+gx,args['baseline']+by+gy,args['color'])
                    x+=advance
                continue
            # Iterate the screen/clip intersection, never a giant off-screen extent.
            x,y,w,h=(args[k] for k in ('x','y','w','h'));cx,cy,cw,ch=self.clip
            for py in range(max(0,y,cy),min(HEIGHT,y+h,cy+ch)):
                for px in range(max(0,x,cx),min(WIDTH,x+w,cx+cw)):
                    color=args['pixels'][(py-y)*w+px-x] if operation=='blit' else args.get('color',0)
                    self._pixel(px,py,color,operation!='clear')
        return len(self.queue)

    def present(self):
        check(not self.queue and not self.pending,'presentation requires drained queue');self.pending=True

    def vsync(self):
        if not self.pending:return False
        self.front,self.back=self.back,self.front
        self.front_coverage,self.back_coverage=self.back_coverage,self.front_coverage
        self.palette,self.back_palette=self.back_palette,self.palette
        self.pending=False;self.frames+=1;self.clip=(0,0,WIDTH,HEIGHT);return True

    def image(self,guest=None):
        if guest is None:guest=Image.new('RGB',(WIDTH,HEIGHT),(0,0,0))
        check(guest.size==(WIDTH,HEIGHT),'guest dimensions');result=guest.convert('RGB').copy()
        for offset,index in enumerate(self.front):
            if self.front_coverage[offset//8] & (1<<(offset&7)):result.putpixel((offset%WIDTH,offset//WIDTH),self.palette[index])
        return result

def golden_library():
    fixture=ROOT/'fixtures/library-v1';data=(fixture/'artwork.bin').read_bytes()
    index=catalog.decode_catalog((fixture/'index.bin').read_bytes());catalog.decode_artwork(data,index)
    palette=[tuple(data[40+i*3:43+i*3]) for i in range(256)]
    # Reference reserves UI colors in a copy and remaps cover colors explicitly.
    colors=[(16,16,16),(245,243,232),(114,114,110),(238,42,36),(247,208,29),(51,181,95),(47,145,214)]+[(0,0,0)]*249
    cover=data[824:824+8320];used=set(cover);check(len(used)<=249,'cover palette budget')
    remap={old:new for new,old in enumerate(sorted(used),7)}
    for old,new in remap.items():colors[new]=palette[old]
    r=Renderer();r.submit('palette',colors=colors);r.submit('fill',x=0,y=0,w=320,h=240,color=0)
    fontroot=ROOT/'assets/fonts/spectrumdeck-v1'
    def text(x,y,value,font='tamzen-12-regular',color=1):r.submit('text',x=x,baseline=y,text=value,font=(fontroot/f'{font}.bin').read_bytes(),color=color)
    text(12,29,'SpectrumDeck','departure-22')
    for i in range(4):r.submit('fill',x=12+i*16,y=37,w=16,h=3,color=3+i)
    text(12,54,'LIBRARY  /  ALL GAMES','tamzen-9-regular',2)
    r.submit('blit',x=12,y=64,w=80,h=104,pixels=bytes(remap[p] for p in cover))
    text(108,78,'Orbit Station','tamzen-14-bold');text(108,96,'48K  /  2 releases','tamzen-9-regular',2)
    text(108,122,'Original UI fixture');text(108,139,'Launch unavailable',color=2)
    r.submit('fill',x=108,y=153,w=104,h=22,color=1);text(118,168,'VIEW DETAILS',color=0)
    text(12,201,'01 / 20','tamzen-9-regular',2);text(12,226,'A Details   B Back   X Controls','tamzen-9-regular')
    r.drain(32);r.present();r.vsync()
    output=ROOT/'design/renderer-reference';output.mkdir(exist_ok=True)
    r.image().save(output/'library-native.png');r.image().resize((960,720),Image.Resampling.NEAREST).save(output/'library-preview.png')
    manifest={'qualification':'host golden fixture; no FPGA scanout or Pocket validation','dimensions':[320,240],'frontSHA256':hashlib.sha256(r.front+r.front_coverage).hexdigest(),'frameBuffersBytes':2*(WIDTH*HEIGHT+WIDTH*HEIGHT//8),'paletteBytes':2*768,'fontSelection':'Tamzen + Departure Mono','queueLimit':32}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest))

if __name__=='__main__':golden_library()
