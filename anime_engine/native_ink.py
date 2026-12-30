"""Render registered artist path recipes directly onto a new native canvas."""
from __future__ import annotations
from contextlib import contextmanager
from PIL import Image,ImageDraw
from .core import integer,number,fail,MAX_ASSET_PIXELS


class NativeInk:
    """Uniform coordinate mapping for explicit artist paths and rig landmarks.

    This rasterizes the source coordinates at the target canvas resolution
    (with optional supersampling), never resizing an existing low-res PNG.
    """
    def __init__(self,width,height,scale=1,offset=(0,0),supersample=2):
        self.width=integer(width,'native width',16,3840)
        self.height=integer(height,'native height',16,3840)
        self.scale=number(scale,'native scale',.1,8)
        if not isinstance(offset,(list,tuple)) or len(offset)!=2:fail('native offset must be [x,y]')
        self.offset=tuple(number(v,'native offset',-8192,8192) for v in offset)
        self.ss=integer(supersample,'native supersampling',1,3)
        if width*height*self.ss*self.ss>MAX_ASSET_PIXELS:fail('native supersampling exceeds drawing pixel budget')

    def point(self,p):
        if not isinstance(p,(tuple,list)) or len(p)!=2:fail('native point requires [x,y]')
        x,y=(number(v,'native coordinate',-8192,8192) for v in p)
        return [self.scale*x+self.offset[0],self.scale*y+self.offset[1]]

    def vector(self,p):
        if not isinstance(p,(tuple,list)) or len(p)!=2:fail('native vector requires [x,y]')
        return [self.scale*number(v,'native vector',-8192,8192) for v in p]

    def points(self,pts):return [tuple(round(v*self.ss) for v in self.point(p)) for p in pts]

    def canvas(self):return Image.new('RGBA',(self.width*self.ss,self.height*self.ss))

    def _image(self,image):
        if image.mode!='RGBA' or image.size!=(self.width*self.ss,self.height*self.ss):fail('ink image must use the registered native working canvas')

    def shape(self,image,points,fill,outline=None,width=2):
        self._image(image);d=ImageDraw.Draw(image);pts=self.points(points)
        if len(pts)<3:fail('shape needs at least 3 points')
        d.polygon(pts,fill=fill)
        if outline:d.line(pts+[pts[0]],fill=outline,width=max(1,round(width*self.scale*self.ss)),joint='curve')

    def stroke(self,image,points,color,width=2):
        self._image(image);ImageDraw.Draw(image).line(self.points(points),fill=color,width=max(1,round(width*self.scale*self.ss)),joint='curve')

    def oval(self,image,box,fill,outline=None,width=1):
        self._image(image)
        if not isinstance(box,(tuple,list)) or len(box)!=4:fail('oval requires pixel-edge bounding box')
        points=self.points([box[:2],box[2:]])
        ImageDraw.Draw(image).ellipse((*points[0],*points[1]),fill=fill,outline=outline,width=max(1,round(width*self.scale*self.ss)))

    def finish(self,image):
        self._image(image)
        return image.resize((self.width,self.height),Image.Resampling.LANCZOS) if self.ss!=1 else image.copy()

    def save(self,image,path):
        # Example convenience; do not overwrite existing artwork.
        with open(path,'xb') as stream:self.finish(image).save(stream,format='PNG')

    @contextmanager
    def bind(self,*modules):
        """Temporarily route existing explicit path recipe functions to this
        native canvas; no raster assets or remote code are imported by this helper.
        Intended for trusted local artist-authored Python recipes."""
        names=('canvas','shape','stroke','oval','save')
        old=[]
        try:
            for module in modules:
                for name in names:
                    if hasattr(module,name):old.append((module,name,getattr(module,name)));setattr(module,name,getattr(self,name))
            yield self
        finally:
            for module,name,value in reversed(old):setattr(module,name,value)

    def map_strip(self,spec):
        """Map explicit mesh section/anchor coordinates, retaining weights
        and sampled test rotations. No change to underlying artist paths."""
        import copy
        data=copy.deepcopy(spec)
        for row in data['sections']:
            row['left']=self.point(row['left']);row['right']=self.point(row['right'])
        for anchor in data.get('anchors',[]):anchor['point']=self.point(anchor['point'])
        return data
