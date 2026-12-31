"""Project-time registered drawing review: scoped shared-source revisions."""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import wave

from PIL import Image, ImageDraw
from anime_engine import project_cels as flow, shot_replace
from anime_engine.timeline import Project
from anime_engine.project_history import _digest
from anime_engine.artist_map import _hash_file


def dump(p,obj):
    p.write_text(json.dumps(obj),encoding='utf-8')


def draw(path,size,tip,color):
    im=Image.new('RGBA',size); d=ImageDraw.Draw(im)
    d.rectangle((8,3,15,11),fill='#ba9867')
    d.polygon([(8,9),(15,9),(tip+2,size[1]-4),(tip-2,size[1]-4)],fill=color)
    im.save(path)


class ProjectCelsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.source=self.root/'original';self.source.mkdir()
        self.art=self.source/'source-scene';self.art.mkdir()
        self.drawings=self.root/'drawings';self.drawings.mkdir()
        rows=[]
        for i,(name,size,color) in enumerate((('eyes',(28,36),'#367caa'),('brows',(24,18),'#b36f47')),1):
            n=f'{i:02d}'
            draw(self.art/(n+'a.png'),size,5,color)
            draw(self.art/(n+'b.png'),size,20,color)
            draw(self.drawings/(n+'.png'),size,13,color)
            rows.append({'id':name,'parent':'head','z':i,'transform':{'x':i*30,'y':i*11},
                         'cels':[{'t':0,'asset':n+'a.png'},{'t':.6,'asset':n+'b.png'}]})
        dump(self.art/'scene.json',{'version':1,'canvas':{'width':144,'height':112,'fps':10,'duration':1.2},
                                    'layers':[{'id':'head','transform':{'x':24,'y':15}},*rows]})
        # Reuse the exact same scene in three independent trimmed shots,
        # with an incoming overlap on the edit shot and another afterward.
        self.project=self.source/'film.json'
        self.doc={'version':1,'canvas':{'width':144,'height':112,'fps':10},
                  'shots':[{'id':'first','scene':'source-scene/scene.json','start':0,'end':7},
                           {'id':'edit','scene':'source-scene/scene.json','start':2,'end':9,'dissolve':2,'dissolve_alpha':'premultiplied'},
                           {'id':'last','scene':'source-scene/scene.json','start':3,'end':10,'dissolve':2}],
                  'audio':'pulse.wav'}
        with wave.open(str(self.source/'pulse.wav'),'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(b'\0\0'*96000)
        dump(self.project,self.doc)
        self.req={'version':1,'shot':'edit','start':7,'end':9,'layers':[
            {'layer':'eyes','pins':[{'id':'a','point':[11,6]}]},
            {'layer':'brows','pins':[{'id':'b','point':[11,6]}]}]}
        self.request=self.root/'request.json';dump(self.request,self.req)
        self.handoff=self.root/'handoff';self.review=self.root/'review';self.result=self.root/'result'

    def prep(self):
        return flow.prepare(self.project,self.request,self.handoff)
    def propose(self):
        self.prep()
        return flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
    def approve(self, rec):
        return flow.apply(self.project,self.request,self.handoff,self.drawings,self.review,self.result,rec['sha256'])
    def source_digests(self):
        return {p.relative_to(self.source).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.source.rglob('*') if p.is_file()}

    def test_real_cli_project_edit_and_shared_shot_preservation(self):
        old=self.source_digests()
        def cli(*args):
            raw=subprocess.check_output([sys.executable,'-m','anime_engine.project_cels',*map(str,args)])
            return json.loads(raw)
        h=cli('prepare',self.project,self.request,'--out',self.handoff)
        self.assertEqual(h['selection']['source_interval'],[4,6])
        self.assertEqual([s['id'] for s in h['selection']['other_shots_using_source']],['first','last'])
        p=cli('plan',self.project,self.request,self.handoff,self.drawings,'--out',self.review)
        self.assertEqual(p['changed_project_frames'],[7,8])
        self.assertFalse(self.result.exists())
        self.assertEqual(cli('apply',self.project,self.request,self.handoff,self.drawings,self.review,
                             '--accept',p['sha256'],'--out',self.result)['sha256'],p['sha256'])
        self.assertTrue(shot_replace.verify(self.result)['valid'])
        self.assertEqual(old,self.source_digests())
        manifest=json.loads((self.result/'film.json').read_text())
        self.assertEqual(manifest['shots'][0],self.doc['shots'][0])
        self.assertEqual(manifest['shots'][2],self.doc['shots'][2])
        self.assertEqual(manifest['audio'],self.doc['audio'])
        self.assertEqual((self.result/'pulse.wav').read_bytes(),(self.source/'pulse.wav').read_bytes())
        a,b=Project(self.project),Project(self.result/'film.json')
        self.assertEqual(a.transition_report(),b.transition_report())
        for f in range(a.frames):
            self.assertEqual(a.frame(f).tobytes()!=b.frame(f).tobytes(),f in (7,8))
        rec=json.loads((self.review/flow.PLAN_NAME).read_text())
        for row in rec['review_frames']:
            for side,proj in (('before',a),('after',b)):
                with Image.open(self.review/'project-review'/row[side]['file']) as im:
                    self.assertEqual(im.tobytes(),proj.frame(row['frame']).tobytes())
        self.assertFalse(list(self.root.glob('.project-cels-review-*')))
        self.assertEqual((self.result/flow.PLAN_NAME).read_bytes(),(self.review/flow.PLAN_NAME).read_bytes())

    def test_single_and_overlap_edit(self):
        self.req['layers']=self.req['layers'][:1]
        # Target source [3,6) includes one incoming dissolve frame.
        self.req.update(start=6,end=9);dump(self.request,self.req)
        p=self.propose()
        self.assertEqual(p['selection']['mode'],'single')
        self.assertEqual(p['changed_project_frames'],[6,7,8])
        self.assertTrue(any(len(r['before']['contributors'])==2 for r in p['review_frames'] if r['changed']))
        self.approve(p)
        a,b=Project(self.project),Project(self.result/'film.json')
        for f in range(a.frames):
            self.assertEqual(a.frame(f).tobytes()!=b.frame(f).tobytes(),6<=f<9)

    def test_stale_source_and_request_fail(self):
        self.prep()
        old=self.project.read_bytes();self.project.write_bytes(old+b'\n')
        with self.assertRaisesRegex(ValueError,'project, request or shot mapping changed'):
            flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
        self.project.write_bytes(old)
        self.req['shot']='last';dump(self.request,self.req)
        with self.assertRaises(ValueError):
            flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
        self.assertFalse(self.review.exists())

    def test_reviewed_native_image_and_candidate_guard(self):
        p=self.propose()
        image=self.review/'project-review'/'before-00007.png';old=image.read_bytes();image.write_bytes(old+b'tamper')
        with self.assertRaisesRegex(ValueError,'review artwork'):
            self.approve(p)
        image.write_bytes(old)
        draw(self.drawings/'02.png',(24,18),14,'#b36f47')
        with self.assertRaises(ValueError):
            self.approve(p)
        self.assertFalse(self.result.exists())

    def test_reject_invalid_interval_and_handoff_or_request_mutation(self):
        old=self.req.copy()
        self.req.update(start=4,end=7);dump(self.request,self.req)
        with self.assertRaises(ValueError):self.prep()
        dump(self.request,old);self.prep()
        path=self.handoff/'context'/'project-context.png'
        raw=path.read_bytes();path.write_bytes(raw+b'tamper')
        with self.assertRaisesRegex(ValueError,'review artwork'):
            flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
        self.assertFalse(self.review.exists())

    def test_resigned_context_board_still_rejected_by_actual_project(self):
        self.prep()
        board=self.handoff/'context'/'project-context.png'
        Image.new('RGB',(1080,720),'#ffdd00').save(board)
        record=self.handoff/flow.HANDOFF_NAME
        data=json.loads(record.read_text())
        data['artifacts']['project-context.png']=_hash_file(board)
        data['sha256']=_digest({k:v for k,v in data.items() if k!='sha256'})
        dump(record,data)
        with self.assertRaisesRegex(ValueError,'board differs'):
            flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
        self.assertFalse(self.review.exists())

    def test_reject_nested_review_and_drawing_symlinks(self):
        p=self.propose()
        orig=self.review/'scene-review';outside=self.root/'other-review';orig.rename(outside);orig.symlink_to(outside,target_is_directory=True)
        with self.assertRaises((ValueError,OSError)):self.approve(p)
        orig.unlink();outside.rename(orig)
        image=self.drawings/'01.png';outside=self.root/'outside.png';image.rename(outside);image.symlink_to(outside)
        with self.assertRaises((ValueError,OSError)):self.approve(p)
        self.assertFalse(self.result.exists())

    def test_archived_second_onion_guide_changed(self):
        self.prep()
        path=self.handoff/'cel'/'02'/'onion-skin.ora'
        path.write_bytes(path.read_bytes()+b'tamper')
        with self.assertRaisesRegex(ValueError,'guide'):
            flow.plan(self.project,self.request,self.handoff,self.drawings,self.review)
        self.assertFalse(self.review.exists())

    def test_exact_approval_required_and_no_overwrite(self):
        p=self.propose()
        with self.assertRaisesRegex(ValueError,'exact reviewed project plan'):
            flow.apply(self.project,self.request,self.handoff,self.drawings,self.review,self.result,'0'*64)
        self.approve(p)
        with self.assertRaisesRegex(ValueError,'output exists'):self.approve(p)

if __name__=='__main__':unittest.main()
