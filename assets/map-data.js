/* ЭкоНорма BY — данные для 3D-карты плотности МСБ/ИП (оценочная визуализация).
   Источники ориентира: Белстат (МСБ/ИП на 01.01.2026), облисполкомы, модель TAM/SAM/SOM проекта.
   Числа по городам — оценочное распределение для пилотной визуализации, согласованное с итогами проекта. */
window.ECO_MAP_DATA = {
  meta: {
    totalMSB: 135000,
    totalIP: 204400,
    avgCheck: 240,
    samRate: 0.40, // доля малых организаций, образующих учётные отходы (из модели SAM)
    somRate: 0.03,
    sourceNote: 'Оценка для визуализации: Белстат (01.01.2026), облисполкомы, модель проекта ЭкоНорма BY'
  },
  // Ключевые точки: областные центры, пилот Витебск, крупные районные центры.
  // msb/ip — оценка количества субъектов МСП (юрлица+микро/малые) и ИП в зоне влияния города.
  // target — оценка целевых организаций с учётными отходами (база для SAM).
  cities: [
    { id:'minsk',      name:'Минск',          region:'г. Минск',           lat:53.9006, lon:27.5590, msb:28500, ip:62000, target:8200,  pilot:false, risk:'high' },
    { id:'vitebsk',    name:'Витебск',        region:'Витебская область',  lat:55.1904, lon:30.2049, msb:3600,  ip:7200,  target:1440,  pilot:true,  risk:'high' },
    { id:'gomel',      name:'Гомель',         region:'Гомельская область', lat:52.4345, lon:30.9754, msb:4200,  ip:9800,  target:1680,  pilot:false, risk:'high' },
    { id:'brest',      name:'Брест',          region:'Брестская область',  lat:52.0976, lon:23.7341, msb:3900,  ip:9100,  target:1560,  pilot:false, risk:'medium' },
    { id:'grodno',     name:'Гродно',         region:'Гродненская область',lat:53.6694, lon:23.8131, msb:3400,  ip:7600,  target:1360,  pilot:false, risk:'medium' },
    { id:'mogilev',    name:'Могилёв',        region:'Могилёвская область',lat:53.8981, lon:30.3325, msb:3200,  ip:6900,  target:1280,  pilot:false, risk:'high' },
    { id:'orsha',      name:'Орша',           region:'Витебская область',  lat:54.5116, lon:30.4258, msb:950,   ip:2100,  target:380,   pilot:false, risk:'medium' },
    { id:'polotsk',    name:'Полоцк',         region:'Витебская область',  lat:55.4879, lon:28.7856, msb:820,   ip:1850,  target:330,   pilot:false, risk:'medium' },
    { id:'novopolotsk',name:'Новополоцк',     region:'Витебская область',  lat:55.5318, lon:28.5987, msb:780,   ip:1600,  target:312,   pilot:false, risk:'amber' },
    { id:'bobruisk',   name:'Бобруйск',       region:'Могилёвская область',lat:53.1384, lon:29.2214, msb:1450,  ip:3400,  target:580,   pilot:false, risk:'medium' },
    { id:'baranovichi',name:'Барановичи',     region:'Брестская область',  lat:53.1327, lon:26.0139, msb:1300,  ip:3200,  target:520,   pilot:false, risk:'medium' },
    { id:'pinsk',      name:'Пинск',          region:'Брестская область',  lat:52.1229, lon:26.0951, msb:980,   ip:2500,  target:392,   pilot:false, risk:'low' },
    { id:'lida',       name:'Лида',           region:'Гродненская область',lat:53.8874, lon:25.3026, msb:900,   ip:2300,  target:360,   pilot:false, risk:'medium' },
    { id:'soligorsk',  name:'Солигорск',      region:'Минская область',    lat:52.7891, lon:27.5415, msb:760,   ip:1700,  target:304,   pilot:false, risk:'amber' },
    { id:'mozyr',      name:'Мозырь',         region:'Гомельская область', lat:52.0495, lon:29.2456, msb:840,   ip:1900,  target:336,   pilot:false, risk:'amber' },
    { id:'borisov',    name:'Борисов',        region:'Минская область',    lat:54.2279, lon:28.5050, msb:1100,  ip:2800,  target:440,   pilot:false, risk:'medium' },
    { id:'molodechno', name:'Молодечно',      region:'Минская область',    lat:54.3167, lon:26.8540, msb:780,   ip:2000,  target:312,   pilot:false, risk:'low' },
    { id:'svetlogorsk',name:'Светлогорск',    region:'Гомельская область', lat:52.6329, lon:29.7389, msb:520,   ip:1200,  target:208,   pilot:false, risk:'amber' }
  ]
};
