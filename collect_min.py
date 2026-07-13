import csv,json,re,subprocess,unicodedata
from collections import Counter,defaultdict
from datetime import date
from pathlib import Path
import pandas as pd
from shapely import wkb

BBOX=(28.65,46.85,29.05,47.20); TARGET=500; OUT=Path('output'); OUT.mkdir(exist_ok=True)
RULES={
'dentistry':('Стоматологии',35,'dentist dental orthodont stomat dentar стомат зуб','15 000–35 000'),
'beauty':('Салоны красоты',45,'beauty_salon beauty cosmet spa makeup eyebrow eyelash frumuse красот brow lash','9 000–22 000'),
'nails':('Маникюр',30,'nail_salon manicure pedicure nail ungh маник ногт','7 000–16 000'),
'barber':('Барбершопы',25,'barber barbershop men_hairdresser барбер frizerie_barbati','8 000–18 000'),
'fitness':('Фитнес-клубы',25,'fitness_center gym health_club personal_trainer pilates fitness sala_de_sport тренаж','12 000–28 000'),
'yoga':('Йога',15,'yoga meditation_center йога yogi meditat','8 000–18 000'),
'bakery':('Пекарни',25,'bakery bread_shop patisserie brutar пекар paine pâine croissant','9 000–22 000'),
'coffee':('Кофейни',35,'coffee_shop cafe tea_room coffee café кофе ceain','9 000–22 000'),
'confectionery':('Кондитерские',25,'dessert_shop cake_shop confectionery candy_store chocolate_shop ice_cream_shop tort cake dulce cofet кондит торт prăjit','9 000–22 000'),
'furniture':('Мебель',30,'furniture_store furniture home_furnishings mattress_store upholstery mobila mobilă мебель canapea saltea','18 000–45 000'),
'kitchens':('Кухни на заказ',15,'kitchen_furniture cabinet_maker kitchen_remodeler kitchen_supply bucatar bucătăr kitchen кухн mobila_la_comanda','20 000–50 000'),
'doors':('Двери',15,'door_shop door_supplier garage_door door_manufacturer usi uși doors двер porti porți','14 000–32 000'),
'windows':('Окна',15,'window_supplier window_installation glazier windows ferestre window окн termopan geam','14 000–32 000'),
'plumbing':('Сантехника',15,'plumbing_supply bathroom_supply sanitary plumber sanitar сантех baie bathroom','14 000–32 000'),
'renovation':('Ремонт квартир',25,'general_contractor remodeler construction_company handyman painter flooring_contractor reparat renovat remont ремонт construct finisaj amenajari','16 000–40 000'),
'interior':('Дизайн интерьера',20,'interior_designer interior_decoration architect design_studio interior дизайн_интерьер amenajari_interio','18 000–45 000'),
'kids':('Детские центры',25,'childrens_club daycare preschool nursery indoor_playground after_school kids copii child детск gradinita grădiniță baby_club','10 000–24 000'),
'courses':('Курсы',25,'learning_center language_school training_center music_school dance_school tutoring_service computer_training academy school scoala curs курс школ training study','10 000–25 000'),
'veterinary':('Ветеринарные клиники',20,'veterinarian veterinary_clinic animal_hospital pet_clinic vet veterinar ветерин','14 000–32 000'),
'grooming':('Груминг',15,'pet_groomer pet_grooming dog_groomer groom грум toaletaj pet_salon','8 000–18 000'),
'detailing':('Детейлинг',20,'car_detailing auto_detailing car_wash vehicle_wrap window_tinting detail детейл polish полиров spalator spălător tint wrap','12 000–28 000'),
'autoservice':('Автосервисы',45,'auto_repair car_repair mechanic tire_shop auto_body transmission_repair oil_change auto_service autoservice автосервис service_auto vulcanizare motors','12 000–30 000')}
SOCIAL=('facebook.com','instagram.com','tiktok.com','youtube.com','linkedin.com','t.me','wa.me')
DIRS=SOCIAL+('google.com','yandex.','2gis.','foursquare.com','tripadvisor.','mapcarta.','openstreetmap.org','yellowpages.','cybo.com','all.biz','kompass.','999.md','point.md','g0.md','diez.md','worldplaces.','rentechdigital.','smartscrapers.','poidata.','booking.com','glovoapp.','restaurantguru.','zoon.','barb.pro','booksy.','fresha.')

def norm(s):
 s=unicodedata.normalize('NFKD',str(s or '')); s=''.join(c for c in s if not unicodedata.combining(c)).lower(); return re.sub(r'\s+',' ',re.sub(r'[^a-z0-9а-яё]+',' ',s)).strip()
def lst(v):
 if v is None:return []
 if isinstance(v,list):return [x for x in v if x not in (None,'')]
 if hasattr(v,'tolist') and not isinstance(v,(str,bytes,dict)):
  try:x=v.tolist();return x if isinstance(x,list) else [x]
  except:pass
 return [v] if v not in ('',{}) else []
def strings(v):
 o=[]
 for x in lst(v):
  if isinstance(x,str) and x.strip():o.append(x.strip())
  elif isinstance(x,dict):
   for k in ('value','url','phone','email'):
    if isinstance(x.get(k),str) and x[k].strip():o.append(x[k].strip());break
 return list(dict.fromkeys(o))
def name_of(v):
 if not isinstance(v,dict):return ''
 if isinstance(v.get('primary'),str):return v['primary'].strip()
 c=v.get('common') or {}
 if isinstance(c,dict):
  for k in ('ro','ru','en','und'):
   if isinstance(c.get(k),str):return c[k].strip()
  for x in c.values():
   if isinstance(x,str):return x.strip()
 return ''
def cats_of(v):
 if not isinstance(v,dict):return []
 return [x for x in [v.get('primary'),*lst(v.get('alternate'))] if isinstance(x,str)]
def classify(name,cats):
 text=norm(name+' '+' '.join(cats)); best=(None,0)
 for k,(_,_,tokens,_) in RULES.items():
  score=sum(5 if norm(t) in norm(' '.join(cats)) else 2 for t in tokens.split() if norm(t) and norm(t) in text)
  if score>best[1]:best=(k,score)
 return best if best[1]>=2 else (None,0)
def geom_xy(g):
 try:
  if isinstance(g,memoryview):g=bytes(g)
  q=wkb.loads(g) if isinstance(g,(bytes,bytearray)) else g; q=q if q.geom_type=='Point' else q.centroid
  return float(q.y),float(q.x)
 except:return None,None
def address_of(v,lat,lon):
 a=next((x for x in lst(v) if isinstance(x,dict)),{})
 free=a.get('freeform') or a.get('address') or '' ; city=a.get('locality') or a.get('city') or 'Chișinău'
 addr=(free if norm(city) in norm(free) else f'{free}, {city}') if free else ', '.join(str(x) for x in (a.get('house_number'),a.get('street'),city) if x)
 mapurl=f'https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=19/{lat:.6f}/{lon:.6f}' if lat is not None else ''
 if not addr:addr=f'Chișinău — точка на карте {lat:.5f}, {lon:.5f}' if lat is not None else 'Chișinău'
 return addr,mapurl
def own_sites(web):return [u for u in web if not any(d in u.lower() for d in DIRS)]
def approach(n):
 return {'dentistry':'Онлайн-запись, услуги, врачи и карта.','beauty':'Услуги, мастера, прайс и запись.','nails':'Портфолио, прайс и кнопка записи.','barber':'Мастера, цены и мобильная запись.','fitness':'Расписание, абонементы и пробная тренировка.','yoga':'Расписание и запись на занятие.','bakery':'Меню, предзаказ и карта.','coffee':'Меню, события и программа лояльности.','confectionery':'Каталог тортов и форма расчёта.','furniture':'Каталог, фильтры и запрос цены.','kitchens':'Портфолио и заявка на замер.','doors':'Каталог и калькуляция.','windows':'Профили и заявка на замер.','plumbing':'Каталог или вызов мастера.','renovation':'Кейсы до/после и расчёт сметы.','interior':'Премиальное портфолио и консультация.','kids':'Программы, группы и пробное занятие.','courses':'Программы, расписание и заявки.','veterinary':'Врачи, услуги, экстренный телефон и запись.','grooming':'Цены, фото работ и запись.','detailing':'Пакеты, фото до/после и запись.','autoservice':'Работы, марки авто и запись.'}.get(n,'Персональный сайт-каталог и заявка.')

p=Path('/tmp/places.parquet')
if not p.exists():subprocess.run(['overturemaps','download',f'--bbox={",".join(map(str,BBOX))}','-f','geoparquet','--type=place','-o',str(p),'--connect_timeout','20'],check=True)
df=pd.read_parquet(p); rows=[]; excluded=[]
for r in df.to_dict('records'):
 name=name_of(r.get('names')); cats=cats_of(r.get('categories')); niche,ms=classify(name,cats)
 if not name or not niche:continue
 web=strings(r.get('websites')); sites=own_sites(web); social=strings(r.get('socials'))+[u for u in web if any(x in u.lower() for x in SOCIAL)]
 phones=strings(r.get('phones')); emails=strings(r.get('emails')); lat,lon=geom_xy(r.get('geometry')); addr,mapurl=address_of(r.get('addresses'),lat,lon)
 ig=next((x for x in social if 'instagram.com' in x.lower()),''); fb=next((x for x in social if 'facebook.com' in x.lower()),'')
 c={'name':name,'niche':niche,'niche_label':RULES[niche][0],'primary_category':cats[0] if cats else '', 'all_categories':' | '.join(cats),'owner':'','legal_name':'','idno':'','address':addr,'latitude':lat,'longitude':lon,'map_url':mapurl,'phone':' | '.join(phones),'email':' | '.join(emails),'instagram':ig,'facebook':fb,'socials':' | '.join(dict.fromkeys(social)),'site':'yes' if sites else 'no','official_site_found':' | '.join(sites),'score':min(10,5+(3 if phones else 0)+(1 if social else 0)+(1 if addr else 0)),'budget_mdl':RULES[niche][3],'approach':approach(niche),'overture_id':str(r.get('id') or ''),'overture_confidence':float(r.get('confidence') or .5),'verification_level':2 if not sites else 0,'verification_note':'Сайт отсутствует в поле websites Overture Maps; требуется финальная поисковая перепроверка.' if not sites else 'Исключено: в Overture Maps указан сайт.','source_overture':'https://docs.overturemaps.org/guides/places/','source_map':mapurl,'checked_at':date.today().isoformat(),'category_match_score':ms}
 (excluded if sites else rows).append(c)
rows.sort(key=lambda x:(x['score'],x['overture_confidence'],bool(x['phone']),bool(x['socials'])),reverse=True); out=[]; seen=set()
for x in rows:
 key=norm(x['name'])+'|'+re.sub(r'\D','',x['phone'])[-8:]
 if key in seen:continue
 seen.add(key);out.append(x)
g=defaultdict(list)
for x in out:g[x['niche']].append(x)
sel=[]; used=set()
for n,(_,q,_,_) in RULES.items():
 for x in g[n][:q]:sel.append(x);used.add(x['overture_id'])
for x in out:
 if len(sel)>=TARGET:break
 if x['overture_id'] not in used:sel.append(x);used.add(x['overture_id'])
sel=sel[:TARGET]
fields=list(sel[0]) if sel else []
with open(OUT/'leadbase_500_candidates.csv','w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(sel)
(OUT/'leadbase_500_candidates.json').write_text(json.dumps(sel,ensure_ascii=False,indent=2),encoding='utf-8')
codex=[{'name':x['name'],'niche':x['niche'],'owner':'','address':x['address'],'phone':x['phone'],'email':x['email'],'ig':x['instagram'],'fb':x['facebook'].replace('https://',''),'site':'no','score':x['score'],'budget':x['budget_mdl'],'approach':x['approach']+' '+x['verification_note']+' '+x['map_url']} for x in sel]
(OUT/'leads_for_codex.json').write_text(json.dumps(codex,ensure_ascii=False,indent=2),encoding='utf-8')
with open(OUT/'excluded_with_website.csv','w',newline='',encoding='utf-8-sig') as f:
 fs=list(excluded[0]) if excluded else fields;w=csv.DictWriter(f,fieldnames=fs);w.writeheader();w.writerows(excluded)
report={'overture_rows':len(df),'relevant':len(rows)+len(excluded),'without_overture_website':len(out),'selected':len(sel),'excluded_with_website':len(excluded),'by_niche':dict(Counter(x['niche'] for x in sel)),'note':'Это кандидаты без сайта в Overture Maps. Следующий этап — веб-поиск каждого названия и телефона.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
