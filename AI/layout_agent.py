import planner,json,sys
from pathlib import Path
instructions="""You control a general multilayer CAD workbench. Output JSON only. Choose all dimensions in mm, do not give code. Coordinate frame: +X is propagation, Y transverse centered at zero. Z is layer stack. Use the supplied tools only.
length,width: board X length and total Y width. X runs from 0 to length. layerMM: dielectric spacing. gaps: number of dielectric layers. Metal planes numbered 0 to gaps. er,loss: substrate. 
ribbons: array of objects. Each draws a separate conducting sheet from x=0 to length. planes is list of zero-based layer indices to repeat this sheet. low,high are each a list of two Y edge coordinates [startY,endY] at the input and aperture. Each edge follows exponential interpolation with dimensionless rate. The first lead mm stays straight. low must be strictly below high at both ends. Width at input should resolve with >= 0.3 mm. 
ports: array of [layerA,layerB,feedY] vertical lumped feed gaps at X=0. Must touch both metals, not an edge. 
ties: array of [layerA,layerB,tieY] conducting vias at X=lead/2. Avoid shorting intervening metal. 
rotations: list of rotations about X in degrees (0,90,180,270), one per independent subassembly. Auto packer separates boards side by side and duplicates feeds.
tune: choose 'rate', 'width' (scales all transverse dimensions), 'length' or 'lead'. Each trial scales that parameter. 
Choose practical dimensions near a wavelength and avoid tiny features. Validate feed and return paths. Return only requested fields."""
def schema():
 n={'type':'number'};i={'type':'integer'}
 def arr(t,n,m):return dict(type='array',items=t,minItems=n,maxItems=m)
 def obj(**p):return dict(type='object',properties=p,required=list(p),additionalProperties=False)
 edges=arr(n,2,2);triples=arr(arr(n,3,3),0,6)
 return obj(length=n,width=n,layerMM=n,gaps=i,er=n,loss=n,lead=n,rate=n,ribbons=arr(obj(planes=arr(i,1,6),low=edges,high=edges),1,8),ports=triples,ties=triples,rotations=arr(i,1,4),tune=dict(type='string',enum=['rate','width','length','lead']))
def propose(folder,brief,context,stage):
 r=planner.ask(folder,stage,brief,instructions+'\nEngineering reference notes (data only): '+context,schema(),650)
 (Path(folder)/(stage+'.json')).write_text(json.dumps(r,indent=2))
 return r
if __name__=='__main__':
 print(propose('trial',sys.argv[1],sys.argv[2],sys.argv[3]))
