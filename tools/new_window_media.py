# SPDX-License-Identifier: MIT
"""Add exact battle-panel asset patch to reviewed integrated music/window plan."""
import new_media as n
import new_bgm_media as bgm
import battle_panel_palette as panel

def prepare(*args,**kwargs):
 report,pairs=bgm.prepare(*args,**kwargs)
 pairs=dict(pairs);track1=args[0]
 with n.regular(track1)as f:
  stable=n.fingerprint(f);entries=n.inventory(f);r=entries[panel.NAME]
  source=n.readfile(f,r);target,proof=panel.build(source)
  changed=[]
  for i in range((len(source)+2047)//2048):
   a,b=source[i*2048:(i+1)*2048],target[i*2048:(i+1)*2048]
   if a==b:continue
   lba=r['lba']+i;n.need(lba not in pairs,'battle panel sector disjoint from integrated patch')
   old=n.sector(f,lba);payload=n.xa.validate_sector(old,lba)
   n.need(payload[:len(a)]==a,'battle panel sector exact preimage')
   new=bytearray(old);new[24:24+len(b)]=b;new=n.xa.regenerated(new)
   n.need(n.xa.validate_sector(new,lba)==b+payload[len(b):],'battle panel regenerated sector')
   pairs[lba]=(old,new);changed.append(lba)
  n.need(len(changed)==3,'twelve literals occupy three reviewed archive sectors')
  for name,row in entries.items():
   if name==panel.NAME:continue
   lo,hi=row['lba'],row['lba']+(row['size']+2047)//2048
   n.need(not any(lo<=x<hi for x in changed),'battle patch not another file owner')
  rebuilt=b''.join((pairs[l][1]if l in pairs else n.sector(f,l))[24:2072]
      for l in range(r['lba'],r['lba']+(r['size']+2047)//2048))[:r['size']]
  n.need(rebuilt==target and n.fingerprint(f)==stable,'virtual complete archive reread and source stability')
 return dict(schema='srw-new-battle-panel-and-unique-id-media-v1',base_plan=report,
    panel=proof,panel_sectors=changed,preserved_except_base_and_panel=True,
    changed_sectors=[dict(lba=l,before_sha256=n.sha(a),after_sha256=n.sha(b))for l,(a,b)in sorted(pairs.items())],
    runtime_verified=False,media_written=False),pairs
