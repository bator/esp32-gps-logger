# GPS Logger – funkciók

Önállóan működő, zsebben vagy autóban hordható GPS nyomvonal-rögzítő. Folyamatosan
rögzíti a helyzetet a saját belső tárhelyére, internet nélkül is, és amint ismert
WiFi-hálózat közelébe ér, feltölti a kész útvonalakat egy saját üzemeltetésű
[Dawarich](https://dawarich.app) szerverre. Beépített kijelzője és a helyi hálózaton
elérhető állapotoldala mutatja, hol jár, mit rögzített, és hogy minden rendben van-e.

---

## Tartalom

1. [Hardver](#hardver)
2. [Helymeghatározás](#helymeghatározás)
3. [Nyomvonal-rögzítés](#nyomvonal-rögzítés)
4. [Megállások felismerése](#megállások-felismerése)
5. [WiFi](#wifi)
6. [Feltöltés a szerverre](#feltöltés-a-szerverre)
7. [Kijelző](#kijelző)
8. [Állapotoldal (webes felület)](#állapotoldal-webes-felület)
9. [Napi előzmények a térképen](#napi-előzmények-a-térképen)
10. [Akkumulátor és energiagazdálkodás](#akkumulátor-és-energiagazdálkodás)
11. [Alvó üzemmód](#alvó-üzemmód)
12. [Diagnosztikai napló](#diagnosztikai-napló)
13. [Megbízhatóság és önhelyreállás](#megbízhatóság-és-önhelyreállás)
14. [Firmware-frissítés WiFi-n (OTA)](#firmware-frissítés-wifi-n-ota)
15. [Biztonság](#biztonság)
16. [Beállítások](#beállítások)
17. [Segédeszközök](#segédeszközök)
18. [Minőségbiztosítás](#minőségbiztosítás)

---

## Hardver

- **Heltec Wireless Tracker** panel: a GNSS-vevő (UC6580) a panelen van, nincs
  külön bekötendő alkatrész.
- 160×80-as színes kijelző, USER gomb, USB-C, opcionális akkumulátor (a panel
  tölti).
- A GNSS a panel saját antennájával működik; a dobozban kapott antenna a nem
  használt LoRa-csatlakozóra való.
- Kb. 4,4 MB tárhely a nyomvonalaknak: ez nagyjából **7 napnyi offline vezetés**.
- Mért pontosság szabad ég alatt állva: a fixek fele 2,3 m-en, 95%-uk 3,8 m-en
  belül; ~26 használt műhold, HDOP ~0,9.

## Helymeghatározás

- **Többrendszerű GNSS:** GPS, Galileo, BeiDou és GLONASS; alapból minden rendszer
  és sáv (L1 és L5) be van kapcsolva, ez beállítással szűkíthető.
- **5 Hz-es vétel, másodpercenként egy tiszta pont.** A másodpercenkénti öt mérést
  lassú mozgásnál átlagolja; 10 km/h felett a másodperc első mérését használja,
  hogy a pont ne késsen a pályán.
- **Rossz mérések kiszűrése:** kimarad minden mérés, ahol a HDOP 5 fölött van,
  vagy a vevő saját hibabecslése 20 m fölött van. Indulás után az első perc csak
  mozgás közben számít (a vevő eleinte ~15 m-rel mellé mér).
- **Sérült adatok elleni védelem:** az ellenőrzőösszegen átcsúszó hibás
  mondatokat, lehetetlen időpontokat, rossz dátumokat (pl. GPS-hét átfordulás)
  és becsült (nem valódi) pozíciókat eldobja.
- **Önjavító vevőbeállítás:** minden indításkor beállítja a vevőt, ellenőrzi,
  hogy átvette-e, és ha a vevő újraindul, elnémul vagy újraindulási hurokba kerül,
  észleli és újra beállítja.
- **Óra:** a pontos időt a GPS-ből veszi; fix előtt NTP-ről (az interneten
  keresztül) is be tudja állítani a kijelző óráját.
- **Műholdlista:** rendszer, jelerősség, magasság, irány és hogy részt vesz-e a
  fixben.

## Nyomvonal-rögzítés

- **Minimális elmozdulás:** új pont csak akkor, ha legalább 1 m-t mozdult
  (állítható).
- **Tömör tárolás:** egy pont átlagosan ~7 bájt, így a tárhely 6-7-szer annyi
  pontot fér el, mint szöveges formában. Veszteségmentes.
- **Áramszünet-biztos fájlok:** a pontokat percenként írja ki; áramkimaradáskor a
  fájl a régi vagy az új állapotában marad, sosem sérül meg félig.
- **Szegmensek és fájlok:** rövid jelvesztés új szegmenst kezd (a térképen nincs
  egyenes vonal a kieső szakaszon), 5 percnél hosszabb kiesés új fájlt.
- **Hosszú blokkolás kezelése:** ha a készülék éppen feltölt vagy keres, a közben
  beérkező másodperceket sorba állítja és egyenletesen ritkítja, így nem lesz lyuk
  a nyomvonalban.
- **Megtelt tárhely:** 32 kB mindig szabadon marad; ha megtelik, a rögzítés szünetel
  és automatikusan folytatódik, amint hely szabadul fel.
- **GPX-export:** a nyomvonalak GPX formátumba alakíthatók (lásd
  [Segédeszközök](#segédeszközök)), és az állapotoldalról is letölthető egy nap GPX-ben.

## Megállások felismerése

Beltérben a GPS akár több tíz métert is „vándorol”, miközben a készülék áll. A logger
ezt pozíció alapján felismeri, és nem rögzít cikcakkot.

- **Megállás kezdete:** két egymást követő egyperces átlag 50 m-en belül.
- **Nincs sodródás a tárhelyen:** az álló helyzetben mért zajos pontokat nem írja
  ki; a megérkezés útja és a távozás eleje viszont megmarad.
- **Otthon:** az otthoni hálózat közelében semmit sem ír (kérésre óránként egy
  „életjel” pontot).
- **Máshol:** 5 percenként egy horgonypontot ír, így a szerveren látszik a
  tartózkodás.
- **Indulás felismerése:** járműnél és gyaloglásnál is megbízhatóan érzékeli, ha
  ténylegesen elindult; egy kiugró hibás mérés vagy visszaforduló kitérő nem számít
  indulásnak.
- **Távozás fix nélkül:** ha a környező WiFi-hozzáférési pontok eltűnnek (pl.
  vonaton, GPS nélkül), a megállást lezárja, így nem ír tovább pontokat a régi helyre.
- **Hazaérkezés fix nélkül:** ha az ajtóban elveszik a GPS, de feljön az otthoni WiFi,
  otthoni tartózkodásként folytatja. A tanult otthoni helyekkel (legfeljebb 4)
  ellenőrzi, hogy tényleg otthon van-e.
- **Megérkezéskor lezárja a nyomvonalat,** így az út már a tartózkodás alatt
  feltöltődik.

## WiFi

- **Akár három hálózat** (pl. otthon, telefonos hotspot, harmadik hely), egyenként
  megjelölhető otthoniként, rejtettként, és megadható fix IP.
- **Okos hálózatválasztás:** az erős otthoni hálózat az első, utána a többi a
  jelerősség szerint; rejtett SSID-k is működnek.
- **A rádió csak akkor van bekapcsolva, amikor kell:** ha minden feltöltődött,
  kikapcsol, és óránként néz újra (állapotoldallal otthon kapcsolódva marad).
- **Visszalépő újrapróbálkozás:** ha nem talál hálózatot vagy a szerver nem
  elérhető, egyre ritkábban próbálkozik, közben a rádió alszik.
- **Router-újraindítás után** gyorsan újra csatlakozik, nem vár egy órát.
- **Powerbank ébrentartás:** 5 másodpercenként egy rövid WiFi-keresés annyi terhelést
  ad, hogy a kis fogyasztásnál magától kikapcsoló powerbankok bekapcsolva maradjanak.
  Saját akkumulátorról ez percenkéntire ritkul.

## Feltöltés a szerverre

- **Dawarich (Overland API):** a kész nyomvonalak a legrégebbitől kezdve, 50 pontos
  csomagokban mennek fel; a még rögzülő fájl nem.
- **Semmi nem megy fel kétszer, semmi nem vész el:** a haladást a készülék fájlonként
  nyilvántartja; megszakadt feltöltés után ott folytatja.
- **A visszautasított csomagokat félreteszi** (nem dobja el), a többi fájl
  feltöltése közben folytatódik.
- **Captive portál felismerése:** ha nem a Dawarich válaszol (pl. szállodai
  bejelentkezőoldal), nem tekinti sikeresnek a feltöltést, és nem törli a pontokat.
- **Hibatűrés:** szerverhiba, lassú hálózat, olvashatatlan fájl esetén
  visszalépő újrapróbálkozás; egy hibás fájl nem tartja fel a többit.
- **GPS-adatfolyam feltöltés közben is:** a lassú szerver sem okoz kiesést a
  nyomvonalban.
- Feltöltés után a fájl törlődik a készülékről.

## Kijelző

- **A napi útvonal** térképszerűen (észak felfelé): az aktuális út pirossal, a
  korábbiak feketével, a nap kezdőpontja és a jelenlegi helyzet jelölve; mellette a
  napi megtett km.
- **Óra** (magyar idő), a fixben részt vevő műholdak száma, WiFi-jelerősség, a
  feltöltésre váró adatok.
- **Akkumulátor:** töltöttség százalékban és a becsült hátralévő idő, színkóddal.
- **GPS-minőség** és **tárhely**: mennyire tele, és még mennyi ideig tud rögzíteni.
- **Kíméli a háttérvilágítást:** állva egy idő után sötétre vált, mozgáskor
  visszakapcsol; a USER gomb egy percre teljes fényerőt ad.
- Újraindítás után az aznapi útvonal azonnal visszajön.

## Állapotoldal (webes felület)

WiFi-n a készülék saját weboldalt szolgál ki (`http://<ip>/`), ugyanez gépi
formában JSON-ként is elérhető.

- **Most:** mozog vagy áll, a fix és a műholdak, a hely címe (utca, kerület,
  város), mióta van itt, sebesség, pontosság, koordináták.
- **Térkép** a nap útvonalával, pontossági körrel és haladási iránnyal.
- **Nap:** a megtett km, a mozgással töltött idő, az utak listája idővonalként
  (indulás, km, időtartam, átlagsebesség, kezdő- és célhely neve), a megállások
  hossza. Egy útra kattintva a térkép rá közelít. A nap letölthető GPX-ben.
- **Logger állapota:** alrendszerenként (GPS-vevő, GPS-kapcsolat, feltöltés,
  tárhely, memória, WiFi, firmware) zöld/sárga/piros jelzés; hány napig elég még a
  tárhely.
- **Égbolt:** műholdtérkép rendszerenként színezve, jelerősség-sávok, összesítő
  értékelés.
- **Diagnosztikai összesítő:** a napló eseményei csoportosítva, pontossági
  idővonal, adatkiesések, újraindulások, frissítések.
- Igazodik a telefon világos/sötét módjához, mobilon is jól használható.
- Hozzáférési tokennel védhető; a térképcsempék és a címkereső szolgáltató
  beállítható.

## Napi előzmények a térképen

- Az utolsó **7 nap** feltöltött útvonalait a készülék megőrzi, és az
  állapotoldal napról napra lapozva megjeleníti.
- Helyhiány esetén először a legrégebbi napok törlődnek, a nyomvonalakat ez nem
  érinti.

## Akkumulátor és energiagazdálkodás

- **Töltöttség és hátralévő idő:** a cella valós lemerülési görbéje alapján
  százalékban, és a fogyás üteméből becsült üzemidő.
- **Automatikus lekapcsolás lemerüléskor:** 3,0 V alatt (állítható) lezárja a
  nyomvonalat, kikapcsolja a GNSS-t és mélyalvásba megy; időnként felébred mérni,
  és ha a cella feltöltődött, magától újraindul. A kijelzőn üres elem jelzi.
- **Töltő felismerése:** USB-n vagy töltés közben nem kapcsol le.
- **Alacsony fogyasztás:** csökkentett processzor-órajel, a rádió csak szükség
  esetén ébred, működés közben ~166 mA.

## Alvó üzemmód

- **Automatikus alvás:** egy órányi megállás után (állítható) a készülék
  mélyalvásba megy: GNSS, kijelző és rádió kikapcsol, a fogyasztás ~15-30 µA
  (becsült).
- **Kézi alvás:** a USER gomb 8 másodperces nyomva tartásával.
- **Ébresztés** a USER gombbal vagy a reset gombbal.
- **Az alvás ideje sem marad üresen:** ébredés után 10 percenként egy-egy
  horgonypontot küld fel arra a helyre, ahol elaludt (legfeljebb 7 napra).
- Elalvás előtt megvárja a függő feltöltéseket; USB-n, frissítés közben vagy
  közvetlenül indulás után nem alszik el.

## Diagnosztikai napló

- A készülék a saját tárhelyére is naplóz: percenként egy állapotsor, valamint
  minden fontos esemény (indulás oka, megállások, WiFi-kiesések, feltöltési hibák,
  GPS-problémák, akkumulátor, frissítések).
- Nagyjából az **utolsó 26 óra** megmarad, forgó fájlokban, korlátozott méretben.
- Megtekinthető soros konzolon, a fájlrendszerből letöltve vagy az állapotoldalon.

## Megbízhatóság és önhelyreállás

- **Hardveres watchdog:** ha valami lefagy, a készülék újraindul.
- **Hiba esetén** a memóriában lévő pontokat kiírja, majd újraindul; a WiFi-,
  feltöltési és frissítési hibák nem indítják újra, csak naplózódnak.
- **Újraindulási hurok elleni védelem:** 5 sikertelen indítás után nem próbálkozik
  tovább, de fél óránként egyszer újra megkísérli.
- **Memóriakezelés:** tartósan kevés memória esetén kontrollált újraindítás.
- **Kihagyó indítás (boot bypass):** egy láb földre húzásával indításkor a logger
  nem indul el, így biztonságosan lementhetők a fájlok.

## Firmware-frissítés WiFi-n (OTA)

- Otthoni hálózaton 10 percenként ellenőrzi, van-e újabb kiadás egy helyi
  webszerveren.
- **Aláírt frissítések:** csak a saját kulccsal hitelesített, lejárati idővel
  rendelkező csomagot fogadja el, és csak újabb verziót.
- **Biztonságos telepítés:** a második programterületre tölt le, ellenőrzi, majd
  az új verzió csak akkor véglegesül, ha két perc után is működik, van WiFi és eléri
  a frissítési szervert. Ellenkező esetben automatikusan visszaáll a régire.
- **Hibás verzió megjegyzése:** az összeomló kiadást nem próbálja újra; a többi
  sikertelen kísérletet visszafogottan ismétli.
- Az állapotoldal kezelőfelülete is a frissítéssel együtt frissül.

## Biztonság

- **TLS-tanúsítvány-ellenőrzés:** megadott gyökértanúsítvánnyal a szerver
  hitelesített; ellenőrzés nélkül alapból nem küld adatot (állítható, hogy otthon
  vagy mindenhol engedje).
- **API-kulcs védelme:** átirányítást nem követ, idegen hálózat címére nem küldi a
  kulcsot.
- **Állapotoldal token:** az adatokat csak a helyes tokennel kérő kliens kapja meg.
- **Aláírt firmware** és lejárati idő a frissítési csomagban.

## Beállítások

Minden a készülék gyökérkönyvtárában lévő `.env` fájlban állítható; hibás érték
esetén az alapértelmezés marad, és a napló jelzi.

| Beállítás | Mire való |
|-----------|-----------|
| `SSID`, `WPA2` (és `…2`, `…3`) | Legfeljebb három WiFi-hálózat |
| `HOME…`, `…_HIDDEN`, `…_WEB` | Otthoni, rejtett, állapotoldalt kiszolgáló hálózat |
| `IP`, `GW`, `MASK`, `DNS` | Fix IP hálózatonként |
| `GEO_URL`, `API_KEY`, `DEVICE_ID` | Dawarich szerver, kulcs, eszközazonosító |
| `HOSTNAME` | Hálózati név |
| `KEEPALIVE` | Powerbank-ébrentartás gyakorisága (vagy kikapcsolás) |
| `HOME_HEARTBEAT` | Otthoni életjel pont gyakorisága |
| `MIN_MOVE` | Minimális elmozdulás új ponthoz |
| `CPU_MHZ`, `CPU_MHZ_UP` | Órajel normál működésben és feltöltéskor |
| `NTP_SERVER` | Időszerver fix előtti időhöz |
| `TFT_LIGHT`, `TFT_IDLE` | Kijelző fényereje és elsötétülési ideje |
| `GPS_SYS` | Használt műholdrendszerek és sávok |
| `DIAG` | Naplózás gyakorisága |
| `VBAT_CUTOFF` | Akkumulátoros lekapcsolási feszültség |
| `SLEEP_AFTER` | Automatikus alvás ideje |
| `WEB`, `WEB_AWAY`, `WEB_TOKEN` | Állapotoldal be/ki, idegen hálózaton is, hozzáférési token |
| `MAP_TILES`, `MAP_GEOCODE` | Térképcsempe- és címkereső szolgáltató |
| `UPLOAD_UNVERIFIED` | Hova mehet nem ellenőrzött feltöltés |
| `OTA_URL`, `OTA_KEY` | Frissítési csomag helye és kulcsa |

## Segédeszközök

- **Telepítő szkript:** a fájlok és a tanúsítvány feltöltése USB-n, ellenőrzéssel.
- **Firmware-építő:** saját firmware készítése, feltöltése USB-n, egyszeri
  átállás az OTA-képes partíciókiosztásra, és frissítési csomag aláírt
  közzététele a helyi szerverre.
- **GPX-átalakító:** a készülékről letöltött nyomvonalfájlokat (a félretett és
  sérült fájlokat is) GPX-re alakítja.
- **Kijelző-betűkészlet generátor** az élsimított feliratokhoz.

## Minőségbiztosítás

- Átfogó automatikus tesztcsomag (több mint ezer ellenőrzés), amely minden változtatáskor
  lefut.
- Szimulációk: áramkimaradás a nyomvonalírás és a frissítés minden lépésénél,
  GPS-vevő hibás viselkedése, sérült adatok (fuzz-teszt), a webes felület
  terheléses és hibás kérései.
- Valós mért adatok (akkumulátor-lemerülési és töltési görbék) a tesztekben.
