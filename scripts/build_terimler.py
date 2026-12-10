# Sözlüğü (hadis/data/terimler.json) üretir. Terim metinleri proje açıklamasıdır; hadis metni alıntılanmaz.
import json
T = []
def t(id, term, cat, short, long="", aliases=(), ar="", see=()):
    T.append({"id": id, "term": term, "category": cat, "ar": ar, "short": short, "long": long,
              "aliases": list(aliases), "see": list(see)})

# --- Temel kavramlar
t("hadis","Hadis","temel","Hz. Peygamber'in (s.a.v.) sözleri, fiilleri, onayları ve vasıflarıyla ilgili rivayetlerin genel adı.",
  "Dar anlamda Peygamber'e nispet edilen söz, fiil ve takrirleri; geniş anlamda sahabe ve tâbiûndan gelen haberleri de kapsar. Her hadis iki kısımdan oluşur: haberi nakledenlerin zinciri (senet) ve nakledilen söz (metin).",
  ["hadith","hadis"],"حديث",["senet","metin","sunnet"])
t("sunnet","Sünnet","temel","Hz. Peygamber'in örnek alınan yolu, uygulaması; hadisler bu yolun yazılı kaydıdır.",
  "Usulcüler çoğu zaman sünneti hadisle eş anlamlı kullanır. Fıkıhta ise farz ve vacip dışında kalan, Peygamber'in devamlı ya da çoğunlukla yaptığı davranışları anlatır.",["sunnah","sünnet"],"سنة",["hadis"])
t("haber","Haber ve eser","temel","'Haber' çoğunlukla hadisle eş anlamlıdır; 'eser' (çoğulu âsâr) daha çok sahabe ve tâbiûndan gelen sözler için kullanılır.","",["eser","athar","asar"],"خبر / أثر",["mevkuf","maktu"])
t("senet","Senet (isnad)","temel","Hadisi Peygamber'e kadar ulaştıran râviler zinciri: 'Bize falan anlattı, o filandan…'",
  "Bir hadisin güvenilirliği önce senedine bakılarak ölçülür: zincirde kopukluk var mı, râviler güvenilir ve hafızası sağlam mı? 'İsnad dindendir; isnad olmasaydı dileyen dilediğini söylerdi' sözü bu yüzden meşhurdur.",
  ["isnad","isnaad","sanad","sened","isnat"],"سند / إسناد",["metin","ravi","muttasil"])
t("metin","Metin","temel","Senedin sonunda gelen, Peygamber'e ya da başka birine ait asıl söz veya olay.",
  "Bir hadis için 'senedi sahih' denmesi metninin de kusursuz olduğunu her zaman göstermez; âlimler metnin başka sağlam rivayetlere ve Kur'an'a uygunluğuna da bakar.",["matn","metn"],"متن",["senet","sahih-metin"])
t("ravi","Râvi","temel","Hadisi duyup başkasına nakleden kişi. Senet, râvilerin peş peşe sıralanmasından oluşur.","",["ravi","narrator","rawi"],"راوي",["senet","sika","cerh-tadil"])
t("sahabi","Sahâbî","temel","Hz. Peygamber'i Müslüman olarak görüp Müslüman olarak vefat eden kişi.",
  "Hadis usulünde sahabenin tamamı 'âdil' (dürüst, güvenilir) kabul edilir; bu yüzden senette sahabînin kim olduğunun bilinmemesi sorun sayılmaz.",["sahabe","sahabi","companion"],"صحابي",["tabii"])
t("tabii","Tâbiî","temel","Sahabeyi görüp onlardan ilim alan kuşak. Onlardan sonrakilere 'tebeu't-tâbiîn' denir.","",["tabiun","tabii","tabiin","tabi'"],"تابعي",["sahabi","maktu"])
t("muhaddis","Muhaddis","temel","Hadisleri senet ve metin yönünden inceleyen, rivayet eden hadis âlimi.","",["muhaddis","muhaddith"],"محدث",[])
t("rivayet","Rivayet","temel","Bir hadisi senediyle birlikte nakletmek; ayrıca aynı hadisin farklı yollardan gelen her bir nüshası.",
  "Câmiu'l-Usûl maddelerinde 'Bir rivayette…' diye başlayan kısımlar, aynı hadisin başka bir yoldan gelen ve lafzı biraz farklı olan şeklini verir.",["rivayet","riwaya","tarik","turuk"],"رواية",["mutabaa"])
t("mutabaa","Mütâbaa ve şâhid","temel","Bir hadisin başka râvilerden de aynı şekilde gelmesi (mütâbaa) veya aynı manada başka bir sahabîden gelmesi (şâhid). İkisi de hadisi güçlendirir.",
  "Zayıf bir senet, mütâbaa ve şâhitlerle desteklenince 'hasen li-gayrihî' derecesine yükselebilir.",["mutabaa","mütabaa","şahid","sahid","şahitleriyle","sahitleriyle"],"متابعة / شاهد",["hasen-ligayrihi","sahih-ligayrihi"])

# --- Dereceler
t("sahih","Sahih","derece","En yüksek derece: senedi kesintisiz, râvileri güvenilir ve hafızası sağlam olan, aykırılık (şâz) ve gizli kusur (illet) taşımayan hadis.",
  "Beykûniyye'nin 3. ve 4. beyitleri bu tanımı verir. Sahih hadisle amel edilir. Buhârî ve Müslim'in kitapları ümmetin büyük çoğunluğunca sahih kabul edilir; bu uygulamada iki kitaba 'koleksiyon düzeyinde sahih' etiketi bu yüzden verilir.",
  ["sahih","saheeh","sahih hadith","sahih hadis","sahihtir","صحيح"],"صحيح",["hasen","zayif","sahih-ligayrihi","isnadi-sahih","koleksiyon-sahih"])
t("sahih-ligayrihi","Sahih li-gayrihî","derece","Kendi senedi hasen derecesinde olan, ama başka yollarla desteklendiği için sahih seviyesine yükselen hadis.",
  "'Li-gayrihî' 'başkası sayesinde' demektir. Yani hadis tek başına değil, diğer rivayetlerle birlikte sahih sayılır.",
  ["sahih lighairihi","sahih li-gayrihi","sahih ligayrihi","sahih li gayrihi","rivayet yollarinin toplami ile sahih"],"صحيح لغيره",["sahih","hasen","mutabaa"])
t("hasen","Hasen","derece","Sahih şartlarını taşıyan ama râvilerinden birinin hafızası sahih râvisi kadar güçlü olmayan hadis. Delil olarak kullanılır.",
  "Hasen, makbul (kabul edilen) hadislerdendir; derecesi sahihin biraz altındadır. Beykûniyye'nin 5. beytinde anlatılır.",
  ["hasan","hasen","hasendir","حسن"],"حسن",["sahih","hasen-ligayrihi","hasen-sahih"])
t("hasen-ligayrihi","Hasen li-gayrihî","derece","Tek başına zayıf olan, ama aynı hadisin başka yollardan da gelmesiyle güçlenip hasen derecesine yükselen hadis.",
  "Buradaki zayıflığın hafif olması gerekir (ör. râvinin hafızasının zayıflığı). Yalancılıkla itham edilen râvilerin rivayetleri bu yolla güçlenmez.",
  ["hasan lighairihi","hasen li-gayrihi","hasen ligayrihi","hasen li gayrihi"],"حسن لغيره",["hasen","zayif","mutabaa"])
t("hasen-sahih","Hasen sahih","derece","Daha çok Tirmizî'nin kullandığı bir ifade. Genellikle hadisin hem sahih hem hasen yollardan geldiğini ya da âlimlerin onu hasen ve sahih arasında değerlendirdiğini anlatır.",
  "Tam olarak neyi kastettiği âlimler arasında tartışmalıdır. Pratikte makbul (kabul edilen) bir derece olarak anlaşılır; bu uygulamada 'sahih' kategorisinde sayılır.",
  ["hasan sahih","hasen sahih"],"حسن صحيح",["hasen","sahih","tirmizi"])
t("zayif","Zayıf","derece","Sahih ve hasenin şartlarından birini veya birkaçını taşımayan hadis. Senette kopukluk ya da güvenilirliği zayıf bir râvi bulunabilir.",
  "Zayıf hadislerin pek çok türü vardır (mürsel, munkatı', münker vb.). Âlimlerin çoğu, ahkâmda (helal-haram) zayıf hadisle amel etmez; bazıları şartlarıyla faziletlerle ilgili konularda kullanılmasına izin verir.",
  ["daif","da'if","dhaif","weak","zayif","zayıf","ضعيف"],"ضعيف",["zayif-ceddan","mevzu","munker","sahih"])
t("zayif-ceddan","Çok zayıf (zayıf ceddan)","derece","Zayıflığı ağır olan hadis; ör. râvisi itham edilmiş ya da hadisi terk edilmiş (metrûk) olan.","Bu tür hadisler başka rivayetlerle de güçlenmez.",
  ["very daif","very da'if","zayif ceddan","daif jiddan","very daif isnaad"],"ضعيف جدا",["zayif","metruk"])
t("mevzu","Mevzû (uydurma)","derece","Peygamber'e yalan yere nispet edilmiş, uydurma söz. Hadis değildir; bilerek rivayet etmek haramdır.",
  "Beykûniyye'nin 32. beyti mevzûu 'Peygamber'e karşı uydurulmuş yalan' diye tanımlar. Uydurma olduğu bilinen bir sözü, uydurma olduğunu belirtmeden nakletmek caiz değildir.",
  ["mawdu","maudu","mawdoo","fabricated","mevzu","mevzû","موضوع"],"موضوع",["batil","zayif"])
t("batil","Bâtıl","derece","Aslı olmayan, uydurma sayılan rivayetler için kullanılan ağır bir hüküm.","Uygulamada 'mevzû' kategorisinde gösterilir.",["batil","baatil","bâtıl"],"باطل",["mevzu"])
t("munker","Münker","derece","Zayıf bir râvinin, güvenilir râvilere aykırı olarak tek başına rivayet ettiği hadis. Zayıf hadis türüdür.",
  "Beykûniyye'nin 30. beytinde 'güvenilirliği teferrüdü kaldırmayan râvinin tek başına naklettiği' diye anlatılır.",["munkar","münker","munker"],"منكر",["saz","zayif"])
t("saz","Şâz","derece","Güvenilir bir râvinin, kendisinden daha güvenilir râvilere veya çoğunluğa aykırı rivayeti.",
  "Sahih hadisin şartlarından biri şâz olmamaktır. Şâz rivayet, aykırı olduğu daha sağlam rivayete tercih edilmez.",["shadh","shaadh","şaz","saz"],"شاذ",["munker","sahih"])
t("metruk","Metrûk","derece","Yalancılıkla itham edilen veya hadisleri âlimlerce terk edilen bir râvinin tek başına naklettiği hadis.","Çok zayıf hadis türlerindendir.",["matruk","matrook","metruk"],"متروك",["zayif-ceddan"])
t("muallel","Muallel (illetli)","derece","Görünüşte sahih olan ama dikkatli incelemede gizli bir kusur (illet) bulunan hadis.",
  "İlleti fark etmek ancak çok sayıda rivayeti karşılaştıran usta muhaddislerin işidir. Beykûniyye'nin 24. beytinde geçer.",["malool","maalool","maloul","muallel","mu'allal","illet","isnaad malool"],"معلل",["sahih"])
t("muztarib","Muzdarib","derece","Senedi veya metni birbirini tutmayan farklı şekillerde nakledilen, hiçbirinin diğerine tercih edilemediği hadis. Zayıf sayılır.","",["mudtarib","muzdarib","muztarib"],"مضطرب",[])
t("mudrec","Müdrec","derece","Metnine veya senedine bir râvinin kendi sözü karışmış hadis.","Râvinin açıklaması hadisin parçası sanılabilir; muhaddisler bunu ayırt eder.",["mudraj","müdrec","mudrec"],"مدرج",[])
t("maklub","Maklûb","derece","Senette bir râvinin adı başkasıyla değiştirilmiş, ya da bir senet başka bir metne bağlanmış hadis.","",["maqlub","maklub","maklûb"],"مقلوب",[])
t("makbul","Makbul ve merdûd","derece","Delil olarak kabul edilen hadisler 'makbul' (sahih ve hasen), kabul edilmeyenler 'merdûd' (zayıf, mevzû vb.) diye ikiye ayrılır.","",["makbul","merdud","maqbul","mardud"],"مقبول / مردود",["sahih","hasen","zayif"])
t("isnadi-sahih","İsnadı sahih / hasen / zayıf","derece","Âlimin sadece senet hakkında hüküm verdiği ifade. Metin hakkında ayrıca bir hüküm içermez.",
  "'İsnadı sahih' demek, metnin şâz veya illetli olmadığını tam olarak garanti etmez. Bu yüzden âlimler bazen hadisin tamamı için değil sadece senedi için hüküm verir.",
  ["sahih isnaad","isnaad sahih","isnadi sahih","isnadi sahihtir","hasan isnaad","isnaad hasan","isnadi hasen","isnadi hasendir","daif isnaad","isnaad daif","sanad daif","sanad sahih"],"إسناده صحيح",["senet","sahih","metin"])
t("sahih-metin","Metni sahih (Sahih Matn)","derece","Senedi zayıf olsa bile metninin (sözün) başka sağlam rivayetlerle doğrulandığını anlatan ifade.","",["sahih matn","matn sahih"],"",["metin","mutabaa"])
t("koleksiyon-sahih","Koleksiyon düzeyinde sahih","proje","Bu uygulamada Buhârî ve Müslim'in bütün hadislerine verilen etiket.",
  "Kaynak veride bu iki kitap için hadis bazında derece yok. Âlimlerin büyük çoğunluğunun bu iki kitabı sahih kabul etmesine dayanarak, senin kararınla iki kitabın tamamı sahih sayılır. Bu bir âlimin tek tek verdiği hüküm değildir.",
  ["koleksiyon","koleksiyon duzeyinde"],"",["sahihayn","sahih"])

# --- Kaynağına göre
t("merfu","Merfû","kaynak","Doğrudan Hz. Peygamber'e nispet edilen söz, fiil veya onay.","Beykûniyye'nin 7. beytinde 'Peygamber'e izafe edilen' diye tanımlanır.",["marfu","merfu","merfû"],"مرفوع",["mevkuf","maktu"])
t("mevkuf","Mevkûf","kaynak","Bir sahabîye ait olan söz veya fiil; Peygamber'e kadar ulaşmaz.",
  "Derece rozetlerinde 'Mauquf Sahih' gibi görürsen: bu söz sahabîye aittir ve ona sahih bir senetle ulaşır, demektir. Peygamber'in sözü olduğu iddia edilmez.",
  ["mauquf","mawquf","muquf","mevkuf","mevkûf"],"موقوف",["merfu","maktu","sahabi"])
t("maktu","Maktû","kaynak","Bir tâbiîye ait olan söz veya fiil.","Rozetlerde 'Maqtu Sahih': söz tâbiîye aittir ve ona sahih senetle ulaşır. Hadis-i şerif değil, bir âlimin sözüdür.",["maqtu","maqtoo","maktu","maktû"],"مقطوع",["merfu","mevkuf","tabii"])
t("kudsi","Kudsî hadis","kaynak","Manası Allah'a, lafzı Peygamber'e ait olan; Peygamber'in 'Allah Teâlâ buyurdu ki…' diye naklettiği hadis.","Kur'an'dan farklıdır: lafzı mucize değildir, namazda okunmaz.",["kudsi","qudsi"],"حديث قدسي",["merfu"])

# --- Senedin bağlılığı
t("muttasil","Muttasıl","senet","Her râvinin bir öncekinden bizzat duyduğu, kesintisiz senet.","",["muttasil","mutasil","muttasıl","connected"],"متصل",["senet","munkati"])
t("musned","Müsned","senet","Senedi kesintisiz olarak Peygamber'e kadar ulaşan hadis. Ayrıca hadisleri sahabe adlarına göre dizen kitap türü (ör. Ahmed b. Hanbel'in Müsned'i).","",["musnad","müsned","musned"],"مسند",["muttasil","merfu"])
t("munkati","Munkatı'","senet","Senedinin bir yerinde râvi düşmüş, kesintili hadis. Zayıf sayılır.","",["munqati","munkati","munkatı"],"منقطع",["muttasil","mursel","muazzal"])
t("mursel","Mürsel","senet","Bir tâbiînin, aradaki sahabîyi anmadan doğrudan 'Peygamber şöyle dedi' diye naklettiği hadis.",
  "Âlimler mürselin delil olup olmadığında ihtilaf etmiştir. Hanefî ve Mâlikîler belirli şartlarla kabul eder; muhaddislerin çoğu zayıf sayar.",["mursal","mursel","mürsel"],"مرسل",["tabii","munkati"])
t("muazzal","Mu'dal","senet","Senedinden peş peşe iki veya daha fazla râvi düşmüş hadis. Zayıf sayılır.","",["mu'dal","mudal","muazzal","mu'zal"],"معضل",["munkati"])
t("muallak","Muallak","senet","Senedinin baş tarafı (musannifin hocası ve sonrası) atılmış hadis.","Buhârî'nin bâb başlıklarında senetsiz andığı rivayetler bu türdendir; Tecrîd-i Sarîh bunları almaz.",["mu'allaq","muallaq","muallak","ta'liq","talik"],"معلق",["tecrid"])
t("tedlis","Tedlîs (müdelles)","senet","Râvinin, aradaki birini gizleyerek hadisi duymadığı birinden duymuş gibi göstermesi.",
  "Beykûniyye'nin 18-20. beyitlerinde iki türü anlatılır. Müdellis bir râvinin 'an' (…den) diye naklettiği rivayet, açıkça 'bana anlattı' demedikçe şüpheli sayılır.",["tedlis","tadlis","mudallis","mudelles","müdellis"],"تدليس",["muanan"])
t("muanan","Muan'an","senet","Senette râvinin 'falandan' (an) diyerek naklettiği, duyup duymadığını açıkça belirtmediği hadis.","",["mu'an'an","muanan","muan'an"],"معنعن",["tedlis"])

# --- Râvi sayısı
t("mutevatir","Mütevâtir","sayi","Her kuşakta yalan üzerinde birleşmeleri düşünülemeyecek kadar çok kişinin naklettiği haber. Kesin bilgi ifade eder.","",["mutawatir","mutevatir","mütevatir"],"متواتر",["ahad"])
t("ahad","Âhâd","sayi","Mütevâtir derecesine ulaşmayan haber. Meşhur, azîz ve garîb diye kısımlara ayrılır.","",["ahad","âhâd"],"آحاد",["mutevatir","meshur","aziz","garib"])
t("meshur","Meşhur","sayi","Her kuşakta en az üç râvinin naklettiği hadis.","Beykûniyye'nin 12. beytinde geçer.",["mashhur","meşhur","meshur"],"مشهور",["ahad","aziz"])
t("aziz","Azîz","sayi","Her kuşakta en az iki râvinin naklettiği hadis.","",["aziz","azîz"],"عزيز",["meshur","garib"])
t("garib","Garîb (ferd)","sayi","Senedinin bir yerinde tek bir râvinin naklettiği hadis. Garîb olmak tek başına zayıflık değildir.",
  "Tirmizî 'hasen garîb', 'sahih garîb' gibi ifadeler kullanır. Humeydî'nin 'Buhârî'nin / Müslim'in ferdi' dediği ise başka bir anlamdadır: hadisi iki kitaptan yalnız birinin rivayet etmesi.",["gharib","garib","garîb","fard","ferd","efrad"],"غريب",["afrad","aziz"])

# --- Kaynak ifadeleri
t("muttefekun-aleyh","Müttefekun aleyh","ifade","'Üzerinde ittifak edilmiş' demektir: hadisi hem Buhârî hem Müslim rivayet etmiştir. Hadis için en güçlü kaynak ifadelerinden biridir.",
  "Bazı müellifler (ör. Mecdüddin İbn Teymiyye) bu ifadeye Ahmed b. Hanbel'i de katar; çoğunluk ise sadece Buhârî ve Müslim için kullanır. HadeethEnc ve Riyâzü's-Sâlihîn de bu ikincisini kasteder.",
  ["muttefekun aleyh","muttefekun","muttefakun aleyh","muttafaq alayh","muttafaqun alaih","متفق عليه"],"متفق عليه",["sahihayn","buhari","muslim"])
t("sahihayn","Sahîhayn","ifade","'İki Sahîh': Buhârî'nin el-Câmiu's-sahîh'i ile Müslim'in Sahîh'i.","",["sahihayn","sahihain"],"الصحيحان",["buhari","muslim","muttefekun-aleyh"])
t("kutubu-sitte","Kütüb-i Sitte","ifade","'Altı kitap': Buhârî, Müslim, Ebû Dâvûd, Tirmizî, Nesâî ve İbn Mâce. Bazı âlimler İbn Mâce yerine Muvatta'ı sayar.",
  "Câmiu'l-Usûl (ve ona dayanan İbrahim Canan'ın eseri) İbn Mâce yerine Muvatta'ı esas alır; Canan, İbn Mâce'deki fazlaları sona eklemiştir. Bu uygulamadaki 'İbn Mâce ilavesi' de bundan gelir.",
  ["kutubu sitte","kütüb-i sitte","kutub-i sitte","six books"],"الكتب الستة",["camiul-usul","ibn-mace"])
t("sunen","Sünen ve 'erbaa'","ifade","Fıkıh konularına göre düzenlenmiş hadis kitabı (Ebû Dâvûd, Tirmizî, Nesâî, İbn Mâce). Bu dördüne 'Sünen-i Erbaa' (dört sünen) veya kısaca 'erbaa' denir.","",["sunen","erbaa","ashab-i sunen","ehl-i sunen"],"السنن",[])
t("tahric","Tahrîc ('… rivayet etmiştir')","ifade","Bir hadisin hangi kitaplarda, hangi senetlerle geçtiğini göstermek. 'Ebû Dâvûd rivayet etmiştir' gibi ifadeler tahrîc bilgisidir.",
  "Bir kitapta geçmek tek başına sahih olmak demek değildir; derece ayrıca belirtilir. Zübeyr Ali Zai'nin derece notlarındaki 'Sahih Bukhari (1602)' gibi atıflar da tahrîc bilgisidir.",["tahric","tahrij","takhrij","rivayet etmistir","ahracahu","rivayet etti"],"تخريج",[])
t("afrad","Buhârî'nin / Müslim'in ferdi","ifade","Humeydî'nin terimi: hadisi Sahîhayn'dan yalnızca biri rivayet etmiş, diğeri etmemiştir.",
  "Humeydî bunu senede göre ayırır: aynı manadaki bir hadis farklı bir senetle diğer kitapta geçse bile, o senetle yalnız birinde geçiyorsa 'ferd' sayılır.",["efrad","afrad","ferdi","infirad"],"أفراد",["humeydi","garib"])
t("zevaid","Zevâid","ifade","Bir kitabın, başka bir grup kitapta bulunmayan fazla hadisleri (ör. İbn Mâce'nin Kütüb-i Sitte'nin diğer beşinde olmayanları). Ayrıca bir eserin editörünün sonradan eklediği kısımlar.",
  "Bu uygulamada iki yerde geçer: 'İbn Mâce ilavesi' (Câmi'de olmayan İbn Mâce hadisleri) ve Tecrîd-i Sarîh'te editör ed-Dağıstânî'nin eklediği 'zevâid' hadisler.",["zevaid","zawaid","zawa'id","ilave"],"زوائد",["ibn-mace-ilavesi","tecrid"])
t("serh","Şerh","ifade","Bir hadis kitabının açıklaması: kelimeler, hükümler, farklı rivayetler ve âlimlerin görüşleri.","Meşhur şerhler: Fethu'l-Bârî (Buhârî, İbn Hacer), el-Minhâc (Müslim, Nevevî).",["serh","sharh","şerh"],"شرح",["ibn-hacer","nevevi"])
t("garibul-hadis","Garîbü'l-hadîs","ifade","Hadislerde geçen az bilinen kelimelerin açıklaması. Câmiu'l-Usûl'de 'şerhü'l-garîb' başlığıyla verilir; bu uygulamada gösterilmez.","",["sharh al-gharib","serhul-garib","garibul hadis"],"غريب الحديث",["camiul-usul"])

# --- Cerh-ta'dîl
t("cerh-tadil","Cerh ve ta'dîl","cerh","Râvilerin güvenilirliğini inceleyen ilim. 'Cerh' râvinin kusurunu, 'ta'dîl' güvenilir olduğunu belirtmektir.","Bir hadisin derecesi büyük ölçüde senetteki râviler hakkındaki cerh-ta'dîl hükümlerine dayanır.",["cerh","tadil","jarh","ta'dil"],"الجرح والتعديل",["sika","adalet-zabt"])
t("sika","Sika","cerh","Hem dürüst (âdil) hem de hafızası ve kaydı sağlam (zâbit) olan güvenilir râvi.","",["thiqah","thiqa","sika","sikadir","sika ravi"],"ثقة",["adalet-zabt","cerh-tadil"])
t("adalet-zabt","Adâlet ve zabt","cerh","Sahih hadis râvisinin iki şartı: adâlet (dindar, dürüst olmak) ve zabt (duyduğunu doğru ezberlemek veya yazıp korumak).","Beykûniyye'nin 4. beytinde 'âdil ve zâbit' diye geçer.",["adalet","zabt","adl","dabt"],"العدالة والضبط",["sika","sahih"])
t("mechul","Mechûl","cerh","Kimliği ya da güvenilirliği bilinmeyen râvi. Rivayeti genellikle zayıf sayılır.","",["majhul","mechul","mechûl"],"مجهول",["zayif"])

# --- Kitaplar
t("buhari","Buhârî (Sahîh-i Buhârî)","kitap","İmam Buhârî'nin (ö. 256/870) el-Câmiu's-sahîh'i. İslam âleminde en güvenilir hadis kitabı kabul edilir.",
  "Tekrarlarıyla 7.000'i aşkın rivayet içerir; tekrarsız sayısı yaklaşık 2.600 civarındadır. Bu uygulamada tekrarsız okuma, Zebîdî'nin Tecrîd-i Sarîh'i ile yapılır.",["buhari","buhârî","bukhari","sahih bukhari","sahih al bukhari","sahih-i buhari","(خ)"],"صحيح البخاري",["muslim","sahihayn","tecrid"])
t("muslim","Müslim (Sahîh-i Müslim)","kitap","İmam Müslim'in (ö. 261/875) Sahîh'i. Buhârî'den sonra en güvenilir kitap sayılır; rivayetleri bir arada ve düzenli verir.",
  "Aynı hadisin farklı senetlerini bir yerde toplar. Kitabın başında hadis ilmine dair bir mukaddime vardır.",["muslim","müslim","sahih muslim","sahih-i muslim"],"صحيح مسلم",["buhari","sahihayn"])
t("ebu-davud","Ebû Dâvûd (Sünen)","kitap","Ebû Dâvûd es-Sicistânî'nin (ö. 275/889) fıkıh konularına göre düzenlediği Sünen'i. Özellikle ahkâm hadisleri için temel kaynaktır.","",["ebu davud","ebû dâvûd","ebu davut","abu dawud","abudawud","sunan abu dawud"],"سنن أبي داود",["sunen"])
t("tirmizi","Tirmizî (Câmi')","kitap","İmam Tirmizî'nin (ö. 279/892) el-Câmi'i. Her hadisten sonra derecesini ve âlimlerin görüşlerini belirtmesiyle tanınır.","'Hasen sahih', 'hasen garîb' gibi ifadeler ondan yaygınlaşmıştır.",["tirmizi","tirmizî","tirmidhi","jami at tirmidhi"],"جامع الترمذي",["hasen-sahih","sunen"])
t("nesai","Nesâî (Sünen)","kitap","İmam Nesâî'nin (ö. 303/915) Sünen'i (el-Müctebâ). Sünenler içinde râvi seçimindeki titizliğiyle bilinir.","",["nesai","nesâî","nasai","sunan an nasai"],"سنن النسائي",["sunen"])
t("ibn-mace","İbn Mâce (Sünen)","kitap","İbn Mâce'nin (ö. 273/887) Sünen'i. Kütüb-i Sitte'nin altıncısı sayılır; diğer beşinde olmayan pek çok hadis içerir.","Bu hadislerin bir kısmı zayıftır; dereceleri kartlarda ayrıca gösterilir.",["ibn mace","ibn mâce","ibnmajah","ibn majah","sunan ibn majah"],"سنن ابن ماجه",["kutubu-sitte","zevaid"])
t("muvatta","Muvatta (İmam Mâlik)","kitap","İmam Mâlik'in (ö. 179/795) Muvatta'ı. Günümüze ulaşan en eski hadis ve fıkıh kitaplarındandır; Medine ehlinin uygulamasını da içerir.","İçinde merfû hadislerin yanında sahabe ve tâbiûn sözleri (mevkûf ve maktû) de çoktur.",["muvatta","muwatta","malik","mâlik","muwatta malik"],"الموطأ",["mevkuf","maktu"])
t("camiul-usul","Câmiu'l-Usûl","kitap","İbnü'l-Esîr'in (ö. 606/1210) Kütüb-i Sitte'yi (İbn Mâce yerine Muvatta ile) tekrarsız ve konulara göre birleştirdiği eser.",
  "Her maddenin başında hadisi hangi kitapların rivayet ettiği harflerle gösterilir: خ Buhârî, م Müslim, د Ebû Dâvûd, ت Tirmizî, س Nesâî, ط Muvatta. İbrahim Canan'ın Kütüb-i Sitte tercümesi bu eserin kısaltması olan Teysîru'l-Vüsûl'e dayanır.",
  ["camiul usul","câmiu'l-usûl","jami al-usul","cami"],"جامع الأصول",["kutubu-sitte","rezin","ibnul-esir"])
t("tecrid","Tecrîd-i Sarîh","kitap","Zebîdî'nin (ö. 893/1488) Buhârî'yi tekrarsız ve senetsiz olarak özetlediği eser (~2.250 madde).","Muallak rivayetleri ve sahabe kıssalarını almaz. Bu uygulamada Buhârî'nin tekrarsız okuması buna göre yapılır.",["tecrid","tajrid","tecrid-i sarih","tajrid sarih"],"التجريد الصريح",["buhari","zebidi","muallak"])
t("cem-sahihayn","el-Cem' beyne's-Sahîhayn","kitap","Humeydî'nin (ö. 488/1095) Buhârî ve Müslim'i sahabe adlarına göre tekrarsız birleştirdiği eser.","Her hadisi 'müttefekun aleyh', 'Buhârî'nin ferdi' veya 'Müslim'in ferdi' başlıkları altında verir.",["cem beynes sahihayn","jam' bayna al-sahihayn","humeydi"],"الجمع بين الصحيحين",["humeydi","afrad"])
t("hadeethenc","HadeethEnc","kitap","HadeethEnc.com: seçilmiş sahih ve hasen hadislerin birçok dile tercümesi ve kısa şerhi (Tercüme Edilmiş Nebevî Hadisler Ansiklopedisi).",
  "İçerik değiştirilmeden, kaynak ve sürüm numarası belirtilerek yayınlanabilir. Bu uygulamadaki Türkçe metinler, sürüm numarasıyla birlikte olduğu gibi gösterilir.",["hadeethenc"],"موسوعة الأحاديث النبوية المترجمة",[])
t("nevevi-kirk","Nevevî'nin Kırk Hadisi","kitap","İmam Nevevî'nin dinin temel esaslarını topladığı 42 hadislik meşhur derlemesi (el-Erbaûn).","",["nawawi","erbain","kirk hadis","forty hadith"],"الأربعون النووية",["nevevi"])
t("rezin","Rezîn ilavesi","kitap","Câmiu'l-Usûl'de başında hiçbir kitap kodu (خ م د ت س ط) olmayan maddeler. Bunlar İbnü'l-Esîr'in Rezîn b. Muâviye'nin (6./12. yüzyıl) eserinden aldığı, altı kitapta bulunmayabilen rivayetlerdir.",
  "Âlimler Rezîn'in bu ilavelerinin bir kısmının kaynağının bulunamadığını belirtmiştir. Bu yüzden ayrı işaretlenir ve dikkatle okunmalıdır.",["rezin","razin","rezin ilavesi"],"رزين",["camiul-usul"])

# --- Âlimler
t("albani","Elbânî (Al-Albani)","alim","Muhammed Nâsırüddîn el-Elbânî (1914–1999). Arnavut asıllı, Şam'da yaşamış muhaddis. Sünenlerin hadislerini tek tek 'sahih' ve 'zayıf' olarak sınıflandırmasıyla tanınır.",
  "Hükümleri çok yaygındır ama bazı hükümleri başka muhaddislerce tenkit edilmiştir. Kartlarda farklı âlimlerin dereceleri yan yana gösterilir.",["al-albani","albani","elbani","elbânî"],"الألباني",["arnaut","zubair"])
t("arnaut","Şuayb el-Arnaût (Shuaib Al Arnaut)","alim","Şuayb el-Arnaût (1928–2016). Şam'da yaşamış, pek çok hadis kitabının tahkikli neşrini hazırlamış muhaddis.","Ebû Dâvûd, İbn Mâce ve Müsned gibi eserlerin neşirlerindeki hadis hükümleri ondan alınmıştır.",["shuaib al arnaut","arnaut","arnaût","şuayb"],"شعيب الأرناؤوط",["albani"])
t("zubair","Zübeyr Ali Zai (Zubair Ali Zai)","alim","Pakistanlı hadis âlimi (20. yüzyıl). Kütüb-i Sitte'nin Urduca neşirlerinde hadislere derece vermiştir.",
  "Derece notlarında sık sık 'Sahih Bukhari (1602) Sahih Muslim (1266)' gibi tahrîc atıfları bulunur. Bu uygulama bu atıfları kullanarak Ebû Dâvûd'daki Buhârî/Müslim tekrarlarını ayıklar.",["zubair ali zai","zubair","zübeyr ali zai"],"زبير علي زئي",["tahric"])
t("muhyiddin","Muhammed Muhyiddin Abdülhamîd","alim","Mısırlı âlim (20. yüzyıl). Ebû Dâvûd'un Sünen'inin yaygın neşrini hazırlamıştır; kartlardaki hükümler bu neşirden gelir.","",["muhammad muhyi al-din abdul hamid","muhyi al-din","muhyiddin"],"محمد محيي الدين عبد الحميد",[])
t("ahmed-sakir","Ahmed Muhammed Şâkir","alim","Mısırlı muhaddis (1892–1958). Tirmizî'nin Câmi'i ve Ahmed b. Hanbel'in Müsned'i üzerine yaptığı tahkiklerle tanınır.","",["ahmad muhammad shakir","ahmed sakir","ahmad shakir"],"أحمد محمد شاكر",[])
t("bessar","Beşşâr Avvâd Ma'rûf","alim","Iraklı tarihçi ve muhaddis (d. 1940). Tirmizî başta olmak üzere birçok eserin tahkikli neşrini hazırlamıştır.","",["bashar awad maarouf","bessar","bashar"],"بشار عواد معروف",[])
t("ebu-gudde","Abdülfettâh Ebû Gudde (Abu Ghuddah)","alim","Suriyeli Hanefî âlim ve muhaddis (1917–1997). Nesâî'nin Sünen'inin neşri ve hadis usulü üzerine çalışmalarıyla tanınır.","",["abu ghuddah","ebu gudde"],"عبد الفتاح أبو غدة",[])
t("fuad","Muhammed Fuâd Abdülbâkî","alim","Mısırlı âlim (20. yüzyıl). Müslim ve İbn Mâce başta olmak üzere hadis kitaplarına bugün yaygın kullanılan numaralandırmayı ve fihristleri hazırlamıştır.",
  "Müslim'deki 'Abdülbâkî numarası' ondan gelir; Zübeyr Ali Zai'nin Müslim atıfları bu numaraları kullanır.",["muhammad fouad abd al-baqi","abd al-baqi","abdulbaki","fuad abdulbaki"],"محمد فؤاد عبد الباقي",[])
t("hilali","Selîm el-Hilâlî (Salim al-Hilali)","alim","Ürdünlü çağdaş hadis araştırmacısı. Muvatta'nın hadislerine verdiği hükümler bu uygulamadaki Muvatta derecelerinin kaynağıdır.","",["salim al-hilali","hilali","selim el-hilali"],"سليم الهلالي",[])
t("nevevi","Nevevî","alim","İmam Nevevî (ö. 676/1277). Şâfiî fakih ve muhaddis; Riyâzü's-Sâlihîn, Kırk Hadis ve Müslim şerhi (el-Minhâc) onundur.","",["nevevi","nawawi","nevevî"],"النووي",["nevevi-kirk"])
t("ibn-hacer","İbn Hacer el-Askalânî","alim","İbn Hacer el-Askalânî (ö. 852/1449). Buhârî şerhi Fethu'l-Bârî ve hadis usulü kitabı Nuhbetü'l-fiker ile tanınır.","",["ibn hacer","ibn hajar"],"ابن حجر",["serh"])
t("ibnul-esir","İbnü'l-Esîr","alim","Mecdüddîn İbnü'l-Esîr (ö. 606/1210). Câmiu'l-Usûl ve garîb kelimeler sözlüğü en-Nihâye'nin müellifi.","",["ibnul esir","ibn al-athir","ibnü'l-esir"],"ابن الأثير",["camiul-usul"])
t("zebidi","Zebîdî","alim","Zeynüddîn Ahmed b. Ahmed ez-Zebîdî eş-Şercî (ö. 893/1488). Yemenli muhaddis; Tecrîd-i Sarîh'in müellifi.","",["zebidi","zabidi","sharji"],"الزبيدي",["tecrid"])
t("humeydi","Humeydî","alim","Muhammed b. Ebî Nasr el-Humeydî (ö. 488/1095). Endülüslü muhaddis; el-Cem' beyne's-Sahîhayn'ın müellifi.","",["humeydi","humaydi"],"الحميدي",["cem-sahihayn","afrad"])
t("beykuni","Beykûnî","alim","Ömer b. Muhammed el-Beykûnî (ö. 1080/1669 civarı). Dımaşklı âlim; hadis usulünü 34 beyitte özetleyen Beykûniyye manzumesinin müellifi.","",["beykuni","bayquni"],"البيقوني",[])

# --- Proje terimleri
t("hesaplanmis","Hesaplanmış eşleşme ve eşleşme skoru","proje","İki kaynak arasındaki bağlantının kaynakta yazmadığını, uygulamanın metin benzerliğiyle bulduğunu gösterir. Skor 0 ile 1 arasındadır; yüksek skor daha güvenilir eşleşme demektir.",
  "Skor, iki metindeki nadir kelimelerin ne kadar örtüştüğüne bakar. Bazen aynı konudaki benzer lafızlı başka bir rivayet eşleşebilir (test edilen örneklerde yaklaşık %2-4). Şüphelendiğinde 'Arapça' kutusunu açıp asıl metne bakabilirsin.",
  ["hesaplanmis","eslesme","computed"],"",["camiul-usul"])
t("tekrarsiz","Tekrarsız okuma","proje","Aynı hadisin farklı rivayetlerini tekrar tekrar okumamak için hazırlanmış okuma listeleri (Buhârî için Tecrîd-i Sarîh, Müslim için Humeydî, Ebû Dâvûd için Zübeyr Ali Zai atıfları).","",["tekrarsiz"],"",["tecrid","cem-sahihayn","zubair"])
t("proje-cevirisi","Proje çevirisi","proje","Konu başlıklarının Türkçesi kaynakta olmadığı için uygulama tarafından çevrilmiştir. Arapça asılları her zaman yanında gösterilir.","",["proje cevirisi"],"",[])
t("yz-tercume","Yapay zekâ tercümesi","proje","Kaynakta Türkçesi bulunmayan metinlerin Claude tarafından yapılmış tercümesi. Bir âlim tarafından kontrol edilmemiştir; Arapça asıl her zaman yanındadır.","",["yapay zeka tercumesi","yz tercumesi"],"",[])
t("ibn-mace-ilavesi","İbn Mâce ilavesi","proje","Câmiu'l-Usûl maddelerinde karşılığı bulunamayan İbn Mâce hadisleri. İbrahim Canan'ın eserinde de bu hadisler sona eklenmiştir.","Liste hesaplanmıştır (metin benzerliği), bu yüzden az sayıda hatalı kayıt içerebilir.",["ibn mace ilavesi"],"",["zevaid","ibn-mace"])

CATS = {"temel":"Temel kavramlar","derece":"Sıhhat dereceleri","kaynak":"Sözün kime ait olduğu","senet":"Senedin bağlılığı",
        "sayi":"Râvi sayısı","ifade":"Kaynak ve kitap ifadeleri","cerh":"Râvi değerlendirmesi","kitap":"Kitaplar","alim":"Âlimler","proje":"Bu uygulamadaki terimler"}
ids = [x["id"] for x in T]; assert len(ids) == len(set(ids))
for x in T:
    for s in x["see"]: assert s in ids, (x["id"], s)
json.dump({"categories": CATS, "terms": T}, open(__import__("pathlib").Path(__file__).resolve().parent.parent / "hadis" / "data" / "terimler.json", "w"), ensure_ascii=False, indent=1)
print(len(T), "terim")

# --- Beykûniyye'de geçen ek terimler
t("musalsal","Müselsel","senet","Senetteki bütün râvilerin aynı söz, hal veya hareketi tekrarlayarak naklettiği hadis (ör. hepsinin hadisi anlatırken tebessüm etmesi).","Beykûniyye'nin 10-11. beyitlerinde örneklerle anlatılır.",["musalsal","müselsel","muselsel"],"مسلسل",["senet"])
t("mubham","Mübhem","senet","Senedinde veya metninde adı anılmayan bir kişi bulunan hadis ('bir adam', 'bir kadın' gibi).","",["mubham","mübhem","mubhem"],"مبهم",["mechul"])
t("ali-nazil","Âlî ve nâzil isnad","senet","Râvi sayısı az olan, Peygamber'e daha az halkayla ulaşan senede 'âlî' (yüksek), sayısı fazla olana 'nâzil' (aşağı) denir.","Muhaddisler âlî senetleri değerli bulur, çünkü halka azaldıkça hata ihtimali azalır.",["ali isnad","nazil","âlî"],"عالٍ / نازل",["senet"])
t("mudebbec","Müdebbec","cerh","Akran iki râvinin her birinin diğerinden hadis rivayet etmesi.","",["mudabbaj","müdebbec","mudebbec"],"مدبج",["ravi"])
t("muttefik-mufterik","Müttefik ve müfterik","cerh","Yazılışı ve okunuşu aynı olan, ama farklı kişilere ait râvi isimleri. Karıştırılmamaları için muhaddisler bunları ayrıca kaydetmiştir.","",["muttefik","mufterik","müfterik"],"المتفق والمفترق",["ravi"])
t("mutelif-muhtelif","Mü'telif ve muhtelif","cerh","Yazılışı aynı olup okunuşu farklı olan râvi isimleri (harekeleri veya noktaları farklı).","Beykûniyye 'hataya düşmekten sakın' diye uyarır; bu isimleri yanlış okumak râvileri karıştırmaya yol açar.",["mutelif","muhtelif","mu'talif"],"المؤتلف والمختلف",["ravi"])
ids = [x["id"] for x in T]; assert len(ids) == len(set(ids))
for x in T:
    for s in x["see"]: assert s in ids, (x["id"], s)
json.dump({"categories": CATS, "terms": T}, open(__import__("pathlib").Path(__file__).resolve().parent.parent / "hadis" / "data" / "terimler.json", "w"), ensure_ascii=False, indent=1)
print(len(T), "terim (ek)")
