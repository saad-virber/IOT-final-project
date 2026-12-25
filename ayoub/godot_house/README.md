# الدار الذكية 3D (Godot 4) — Smart Home 3D walkthrough

هادا مشروع Godot كيخليك **تدخل للدار وتتمشى فيها بشخصية** بحال شي لعبة third-person (بحال GTA)، وكل جهاز فالدار (الباب، الضو، الكليماتيزور، المنقي ديال الهوا، الصابونة، الروبو ديال الشطيب) **مربوط بالسيرفر ديالنا بـ Python عبر TCP socket**، وكيهضر بنفس الـ protocol v1 ديال المشروع.

القاعدة الأساسية: **Godot غير client زايد**. ما كيقرر حتى حاجة بوحدو. السيرفر هو لي كيقول "الباب تحل"، و Godot كيبين داكشي فـ 3D. إلا طاح Godot، المشروع ديال Tkinter كيبقى خدام عادي.

---

## 0. جديد (25 دجنبر): الدار ديال 3D هي نفس الدار ديال DAR

دابا الـ 3D كيبان **بحال الـ central app بالضبط**:

| شنو | كيفاش |
|---|---|
| **نفس التصميم ديال الدار** | الكوزينة لفوق على اليسار، الصالون لفوق على اليمين، المدخل (hall) لتحت على اليسار، بيت النعاس لتحت على اليمين، والجردة على اليمين فيها terrasse والخصة على شكل نجمة. الباب، الممرات، الحيط ديال الزاج والشراجم فنفس البلايص. |
| **نفس الأرقام** | `scripts/plan.gd` فيه نفس الأرقام ديال `ayoub/smart_ui/house_map.py` (ورقة 900 × 560). القاعدة: `x = (u − 332) × 16/604` و `z = (v − 260) × 12/460` متر. يعني كل جهاز (AC، TV، الروبو...) فنفس البلاصة لي فالـ plan. |
| **الروبو كيتحرك بحال الـ plan والـ window** | `scripts/motion.gd` هو نفس الكود ديال `smart_ui/motion.py` (VacuumMotion): progress 40% = النقطة لي فـ 40% من الطريق `VACUUM_ROUTE`. PAUSED = واقف، DOCKING = كيرجع للـ dock فـ 5 ثواني، والأرض لي تشطبات كتبان بخط فاتح. |
| **نفس السرعات** | الهوا ديال الـ AC، المروحة ديال الـ purifier، الطنبور ديال الصابونة، الريدو (40% فالثانية)، الرشاش، الجرس (3 ثواني): كلهم من `motion.py`. |
| **نفس الكلام والألوان** | فوق كل جهاز كاين بلاكة بحال لي فالـ plan: `AC  24°C cooling`، `VACUUM  cleaning 40%`، `LIVING ROOM  45% warm`... (`scripts/ui/dar.gd` = نفس `summary()` ديال `house.py` ونفس الألوان ديال `theme.py`). |
| **الواجهة DAR** | الـ HUD فيه اللوگو، `SERVER LIVE`، `11 OF 11 DEVICES ONLINE` والساعة. التيليفون (Tab) بنفس الألوان، نفس الأيقونات ديال الأجهزة والسيناريوهات العشرة. |
| **زر M = plan view** | كتشوف الدار من الفوق بلا سقف، بحال الـ plan ديال الـ central app. زيدها حدا الـ central app فالعرض والأستاذ يشوف بلي هوما بجوج نفس الشي. |

**كيفاش تشغلو مع البرنامج الحقيقي:** دبل-كليكي على `start_smart_home.bat` (كيشغل `run_all.py`: الـ central app + 11 window)، ومن بعد حل Godot ودوز على F5. الـ mock باقي كاين غير يلا بغيتي تيستي بلا البرنامج الحقيقي.

**التيستات لي دوزنا (25 دجنبر، مع البرنامج الحقيقي DAR + 11 window):** `--selftest` 13/13 جواب صحيح، `--walktest` 6/6 PASS، `--vacuumcheck` PASS (الروبو ما كيبعدش على الـ progress بكثر من 2%، وكيرجع للـ dock)، `tools/central_e2e.tscn` 10/10 PASS.

---

## 0b. جديد: الناس فالدار (25 دجنبر)

- فالدار كاين **مول الدار** (OWNER) و **9 ديال الضياف** (GUEST1..GUEST9). كيتحركو حسب السيناريو اللي خدام فالـ central app.
- القواعد ماشي ف Godot: كاينين ف `ayoub/smart_ui/people.py` (نفس الملف كيستعملو الـ central app والـ windows). `scripts/people.gd` هو نسخة سطر بسطر منو، بحال `motion.gd` مع `motion.py`. **إلا تبدل `people.py` خاص `people.gd` يتبدل حتى هو.**
- الـ central app ما كيصيفطش البلايص ديال الناس. كيصيفط غير سطر واحد ملي كيبدا سيناريو (وملي كيتكونيكطا Godot):
  `EVT|0|SYS:PEOPLE:scene=GOOD_NIGHT,before=PARTY,lasted=62.0,age=0.0`
  ومن هاد السطر كل واحد (Godot، الـ plan، الـ windows) كيحسب نفس البلاصة، حيت البلاصة كتعتمد غير على الوقت من بداية السيناريو. التيست قارن 8010 بلاصة بين Python و Godot: أكبر فرق 0.0007 unit.
- شنو كيوقع:
  - **PARTY**: الضياف كيجيو من الزنقة واحد ورا واحد، كيدخلو من الباب، كيشطحو فالصالون، كيشربو فالكوزينة، وجوج فبيت النعاس. مول الدار كيشطح وكيمشي للكوزينة.
  - **GOOD_NIGHT** من بعد PARTY: مول الدار كيودع الضياف فالـ hall، الضياف كيخرجو واحد ورا واحد، ومن بعد كيمشي ينعس فالناموسية.
  - **MOVIE**: مول الدار جالس فالفوطوي مقابل التلفازة. **STUDY**: كيقرا فالفوطوي. **MORNING**: الشرجم، كيطيب، كياكل. **CLEANING**: الماشينة، الكوزينة، كيمسح. **HOME**: كيحط السوارت، التلاجة، الفوطوي.
  - **LEAVE_HOME / VACATION**: كلشي كيخرج. **EMERGENCY**: كلشي كيجري لبرا قدام الدار.
- الباب ديال الدار كيتحل ملي كيدوز شي واحد (غير فالصورة، القفل ما كيتبدلش).
- الشخصيات: KayKit (CC0) بلا سلاح، بنفس ألوان الحوايج ديال الـ central app (`people_view.py`).
- الملفات: `scripts/people.gd` (القواعد)، `scripts/people/person.gd` (شخص واحد: الموديل والأنيميشن)، `scripts/people/people_view.gd` (كيقرا `SYS:PEOPLE` وكيرسم الناس).
- التيست: `godot --headless --path . -- --peopletest` (نفس الأجوبة ديال people.py، 67 طريق ما كيقيسوش الحيوط ولا الأثاث، PARTY → GOOD_NIGHT). تصاور: `-- --peopleshots`.

## 1. شنو خاصك

| الحاجة | فين تلقاها |
|---|---|
| **Godot 4.8** (النسخة العادية، ماشي .NET) | godotengine.org/download → Windows → "Godot Engine" |
| **Python 3** | عندك ديجا (هو لي خدامين بيه فالمشروع) |

Godot ما كيحتاجش install: كتفك الـ zip وكتحل `Godot_v4.8-stable_win64.exe` نيشان.

> تيستيناه بـ Godot 4.8. خاصو يخدم حتى بـ 4.4 ولا 4.5، ولكن 4.8 هي لي مضمونة.

---

## 2. كيفاش تشغلو (5 دقايق)

**الخطوة 1 — شعل السيرفر (mock)**

حل terminal فالدوسي `godot_house` وكتب:

```
python mock_server/mock_central.py
```

ولا دبل-كليكي على `start_mock_server.bat`. غادي تشوف:
`Mock central app listening on 0.0.0.0:5000`

هاد الـ mock كيتصرف بحال الـ central app **و** الستة ديال الأجهزة فنفس الوقت، باش تقدر تيستي الـ 3D قبل ما يكمل الـ central app الحقيقي. ملي يكمل `central_app.py` ديالنا، غير طفي الـ mock وشعل الحقيقي (شوف القسم 7).

**الخطوة 2 — حل المشروع فـ Godot**

1. شعل Godot → **Import** → ختار الملف `godot_house/project.godot` → **Import & Edit**.
2. أول مرة كياخد شي ثواني باش يدير import.
3. ورك **F5** (ولا ▶ لفوق على اليمين).

غادي تبان الشخصية فالجردة قدام الدار، بالليل (ورك N للنهار). لفوق على اليسار خاصك تشوف بالخضر:
`● Central app 127.0.0.1:5000 ONLINE`

إلا بان بالحمر "reconnecting..." معناها السيرفر ماشي شاعل. Godot كيعاود يحاول كل 2 ثواني بوحدو، غير شعل السيرفر.

---

## 3. الأزرار

| الزر | شنو كيدير |
|---|---|
| W A S D | تمشى (الشخصية كتمشى لجيهة الكاميرا) |
| Shift | جري |
| Space | نقز |
| الماوس | دور الكاميرا |
| Molette | قرب / بعد الكاميرا |
| **V** | third-person ⇄ first-person |
| **Tab** | الشخصية كتخرج التيليفون: التيليكوموند ديال الدار كاملة |
| **E** | ملي تشوف فشي جهاز (كيبان `[E] Smart AC`)، كيتحل التيليفون ديريكت على الصفحة ديالو |
| Esc | سد الـ panel / طلق الماوس |
| **1** | Scenario "Home" (رجعت للدار) |
| **2** | Scenario "Leave Home" (خرجت من الدار) |
| N | نهار / ليل (فالليل الضو كيبان مزيان) |
| L | خبي / بين الـ log ديال الـ protocol (بنفس الألوان ديال Activity: CMD زرق، ACK خضر، ERR حمر، EVT صفر) |
| **M** | plan view: الدار من الفوق بحال الـ plan ديال الـ central app |

فالتيليفون:
- الصفحة الأولى: carré لكل جهاز فيه الحالة ديالو live، ولتحت السيناريوهات العشرة (Home, Leave Home, Movie, Good Night, Morning, Cleaning, Study, Party, Vacation, Emergency).
- صفحة الجهاز: ONLINE/OFFLINE، الحالة بنفس الكلام ديال الـ plan (مثلا `24°C cooling`)، الحالة كاملة (key = value)، وسطر لكل أمر: رقم (SpinBox) ولا اختيار (liste) ومن بعد **SEND**.
- لتحت كيبان السطر لي تصيفط (`→ CMD|..`) والجواب (`← ACK|..` بالخضر ولا `← ERR|..` بالحمر).

لتحت على اليسار كاين **الـ log ديال الـ socket**: كل سطر خارج (→) ولا داخل (←) كيبان live. هادا هو لي غادي يبين للأستاذ أن الـ 3D ماشي فيديو، راه protocol حقيقي.

---

## 4. Demo ديال 2 دقايق للأستاذ (اقتراح)

1. **برا الدار، بالليل.** "هادي الدار ديالنا. كل جهاز فيها client ديال الـ central app."
2. **قرب للـ keypad حدا الباب، ورك E → `UNLOCK`.**
   الباب كيتحل، والضو ديال الـ HALL كيتشعل **بوحدو**. علاش؟ حيت السيرفر توصل بـ `EVT|0|LOCK:UNLOCKED:source=APP` و عندو rule: "إلا تحل الباب، شعل ضو الـ hall". بين ليه الـ log.
3. **دخل للـ salon، ورك E على الكليما → `SET_TEMP:22`.** الهوا كيخرج (particles زرقين)، وحرارة البيت كتنقص كل ثانية.
4. **كتب `AC:SET_TEMP:99`** → `ERR|..|AC:E_RANGE:temp must be 16-30`. "الـ protocol كيرفض الأوامر الغالطين بـ error code واضح."
5. **ورك 2 (Leave Home).** الضو كيطفا، الكليما كتطفا، الباب كيتسد، والروبو كيبدا يشطب. فوق كيبان التقدم ديال الـ scenario خطوة بخطوة.
6. **فالـ terminal ديال السيرفر كتب `offline VACUUM`.** الروبو كيولي رمادي "OFFLINE"، وأي أمر ليه كيرجع `E_OFFLINE`. كتب `online VACUUM` كيرجع. "النظام ما كيطيحش ملي جهاز كيتقطع."
7. **(Bonus)** كتب `smoke` فالسيرفر → PM2.5 كيطلع لـ 180 → الـ rule كيدير `PURIFIER:SET_SPEED:3` بوحدو، والحلقة كتولي حمرا وكترجع خضرا شوية بشوية.
8. **(Bonus)** طفي السيرفر وشعلو عاوتاني: Godot كيبان "reconnecting..." ومن بعد كيرجع ONLINE بوحدو.

أوامر الـ terminal ديال الـ mock: `LOCK:UNLOCK` (أي أمر)، `scenario HOME`، `offline VACUUM`، `online VACUUM`، `smoke`، `list`، `help`، `quit`.

---

## 5. كيفاش خدام الـ socket (هادا هو لي خاصك تفهم مزيان)

### الصورة الكبيرة

```
   Tkinter devices (AC, LIGHT, LOCK ...)        Godot 3D (VIEW3D)
              \   TCP, port 5000                 /  TCP, port 5000
               \                                /
                 ------>  central_app.py  <-----
                          (TCP server)
```

الـ central app هو الـ **server**. كاع الأجهزة و Godot هوما **clients** كيتكونيكطاو ليه. Godot عندو نفس "الحقوق" ديال أي واجهة: كيصيفط `CMD` وكيتوصل بـ `ACK`/`ERR`/`EVT`.

### شكل الميساج (protocol v1)

```
KIND|ID|DEVICE:COMMAND:PARAMS\n
```

| مثال | المعنى |
|---|---|
| `HELLO\|0\|VIEW3D:REGISTER:v1` | Godot كيقدم راسو للسيرفر |
| `ACK\|0\|VIEW3D:OK:registered` | السيرفر قبلو |
| `EVT\|0\|LOCK:STATE:state=LOCKED,auto_lock=30` | الحالة الكاملة ديال جهاز |
| `CMD\|7\|LOCK:UNLOCK` | Godot كيطلب يتحل الباب، رقم الأمر 7 |
| `ACK\|7\|LOCK:OK:state=UNLOCKED,...` | تم، بنفس الرقم 7 |
| `ERR\|8\|AC:E_RANGE:temp must be 16-30` | مرفوض، بالسبب |
| `EVT\|0\|LOCK:UNLOCKED:source=APP` | حاجة وقعات بوحدها |
| `PING\|0\|SYS:PING` / `PONG\|0\|SYS:PONG` | نبض القلب، كل 5 ثواني |

### الرحلة ديال ميساج واحد (من الضغطة حتى الباب يتحل)

1. كتورك `UNLOCK` فالـ panel → `hud.gd` كيعيط لـ `IoT.send_body("LOCK:UNLOCK")`.
2. `iot_client.gd` كيعطيه رقم جديد (مثلا 7)، كيبني السطر بـ `Protocol.build()`، كيزيد `\n` وكيحولو لـ bytes UTF-8، وكيصيفطو بـ `put_data()`. كيحفظ 7 فـ `_pending` مع الوقت.
3. السيرفر كيقرا السطر، كينفذ، كيجاوب `ACK|7|LOCK:OK:...` وكيصيفط `EVT|0|LOCK:UNLOCKED:source=APP` لكاع الـ clients.
4. فـ Godot، `_process()` كتعيط لـ `_peer.poll()` كل frame، كتقرا البايتات لي وصلو، كتزيدهم فـ buffer، وكتقطع عند كل `\n`.
5. كل سطر كاين `Protocol.parse()`: كيقسم على `|` لـ 3 أجزاء، ومن بعد الجزء الثالث على `:` (ماكسيموم 2 مرات).
6. `ACK|7` → كيلقا 7 فـ `_pending` → كيمسحو → signal `command_result` → الـ panel كيبين السطر بالخضر.
7. `EVT ... STATE` → signal `device_state` → `door_lock.gd` كيدير `_apply_state()` → الباب كيدور 100 درجة.

### 5 نقط خاصك تعرف تشرحهم

**أ. علاش `\n`؟ (sticky packets)** TCP ماشي ميساجات، هو stream ديال bytes. `recv` وحدة يقدر يجيب نص ميساج ولا 3 ميساجات لاصقين. حنا كنجمعو البايتات فـ buffer وكنقطعو عند كل `\n`. هادي نفس الفكرة لي فالـ PDF ديال أول درس. (`_read_lines()` فـ `iot_client.gd`)

**ب. علاش ما كاينش thread فـ Godot؟** فـ Python كنستعملو thread لكل socket + `queue.Queue` حيت `recv()` كيبلوكي و Tkinter ماشي thread-safe. فـ Godot، `StreamPeerTCP` هو **non-blocking**: كل frame (60 مرة فالثانية) كنسولو "واش وصل شي حاجة؟" بـ `poll()` و `get_available_bytes()`. كلشي فالـ main thread، داكشي علاش ما محتاجينش lock.

**ج. الـ ID.** كل `CMD` عندو رقم جديد، والجواب كيرجع بنفس الرقم. هكا إلا صيفطنا 5 أوامر مرة وحدة، كنعرفو كل جواب ديال أش من أمر. إلا ما جا والو فـ 3 ثواني → `E_TIMEOUT`.

**د. الحالة جاية غير من السيرفر.** Godot ما كيبدلش الحالة بوحدو ملي كتورك زر، كيستنى `ACK`/`EVT STATE`. هكا الـ 3D، الـ dashboard، والـ Tkinter ديما متفقين. (هادا هو "single source of truth".)

**هـ. الصحة ديال الكونيكسيون.** PING كل 5 ثواني. إلا ما جا والو 15 ثانية → كنعتبرو السيرفر مات، كنسدو وكنعاودو. إلا تقطعات → كنعاودو كل 2 ثواني بوحدنا (`RECONNECT_EVERY`).

---

## 6. الملفات

```
godot_house/
├─ project.godot              إعدادات المشروع + autoload "IoT"
├─ scenes/main.tscn           الدار كاملة (مولدة من tools/build_house.gd)
├─ scripts/
│  ├─ net/protocol.gd         build / parse ديال السطر  ← مهم
│  ├─ net/iot_client.gd       الـ TCP client، buffer، IDs، ping، reconnect  ← أهم ملف
│  ├─ devices/smart_device.gd الأب ديال كاع الأجهزة: كيسمع للـ signals
│  ├─ devices/door_lock.gd    الباب + keypad
│  ├─ devices/light_system.gd 4 ديال الضواو (LIVING, KITCHEN, BEDROOM, HALL)
│  ├─ devices/ac.gd           الكليما + الهوا لي خارج
│  ├─ devices/purifier.gd     المنقي، اللون على حساب PM2.5
│  ├─ devices/washer.gd       الصابونة، الطنبور كيدور على حساب المرحلة
│  ├─ devices/vacuum.gd       الروبو كيتحرك فالصالون ويرجع للـ dock
│  ├─ player.gd               الشخصية third-person: حركة، animations، كاميرا، raycast
│  ├─ ui/hud.gd               الشاشة: status، log، panel
│  └─ main.gd                 الأزرار، نهار/ليل، scenarios
├─ shaders/                   المواد: باركي، زليج، صباغة، عشب، حجر، قرمود (بلا صور)
├─ assets/                    موديلات 3D فابور (KayKit، CC0)
├─ tools/
│  ├─ build_house.gd/.tscn    كيبني الدار من الكود (حيوط، بيوت، أثاث، أجهزة)
│  ├─ shots.gd                كياخد صور (للتيست)
│  └─ walktest.gd             تيست ديال الفيزيك (الباب، الأرض)
└─ mock_server/
   ├─ mock_central.py         سيرفر تجريبي (app + 6 أجهزة)
   └─ test_viewer.py          client نصي صغير، كيتكونيكطا بحال Godot
```

---

## 7. باش نربطوه بالـ central app الحقيقي (للي كيكتب `central_app.py`)

خاص الـ central app يزيد 4 حوايج صغار باش يقبل Godot (ولا أي "viewer"):

1. **التسجيل:** ملي يجي `HELLO|0|VIEW3D:REGISTER:v1`، جاوب `ACK|0|VIEW3D:OK:registered`، وحطو فليستة ديال الـ viewers (ماشي ديال الأجهزة). من بعد صيفط ليه الحالة ديال كل جهاز: `EVT|0|AC:STATE:...`، ولا `EVT|0|AC:OFFLINE` إلا الجهاز ماشي متكونيكطي.
2. **الأوامر:** ملي يصيفط الـ viewer `CMD|7|LOCK:UNLOCK`، الـ app كيصيفط الأمر للجهاز بـ **ID ديالو هو** (مثلا 31)، وملي يجي `ACK|31|...` كيرجعو للـ viewer بـ **7**. (dictionary: `app_id -> (viewer_socket, viewer_id)`)
3. **الحالة:** من بعد كل `ACK` من جهاز، صيفط للـ viewers `EVT|0|DEVICE:STATE:<الحالة كاملة>`. والـ `EVT` لي جاو من الأجهزة (UNLOCKED, DONE, ALARM ...) عاودهم للـ viewers كيف ما هوما.
4. **online/offline:** ملي يتكونيكطا جهاز ولا يتقطع: `EVT|0|VACUUM:ONLINE` / `EVT|0|VACUUM:OFFLINE`.

الـ mock كيدير هاد الأربعة كاملين: شوف `handle_line()` و `execute()` فـ `mock_central.py`.

**الأسماء ديال الحالة لي كيقرا Godot** (حروف صغار، `key=value` مفرقين بـ `,`):

| جهاز | keys |
|---|---|
| AC | `power` ON/OFF، `temp`، `room`، `mode`، `fan` |
| LIGHT | `living`=ON/OFF، `living_brightness` 0-100، `living_color` WARM/COOL/RED/BLUE (ونفس الشي لـ `kitchen`, `bedroom`, `hall`) |
| PURIFIER | `power`، `speed` 1/2/3/AUTO، `level`، `pm25` |
| VACUUM | `status` IDLE/CLEANING/PAUSED/DOCKING/DOCKED، `battery`، `progress`، `mode` |
| WASHER | `status` IDLE/RUNNING/PAUSED/DONE، `program`، `phase` FILL/WASH/RINSE/SPIN، `remaining` (ثواني) |
| LOCK | `state` LOCKED/UNLOCKED، `auto_lock`، `keypad` |

إلا الأجهزة ديال الفريق استعملو أسماء أخرين، يا إما يبدلوهم، يا إما نبدلو الـ key فالـ script ديال الجهاز فـ Godot (كل واحد فيه `s("key")` قليلة).

**ملاحظة:** `LOCK:KEYPAD:<pin>` (الـ PIN من الـ keypad لي برا الباب) **ماشي** فالـ protocol v1 المجمد. هو اقتراح. إلا وافق الفريق، زيدوه للـ spec؛ إلا لا، حيدو الزرين `KEYPAD:...` من `tools/build_house.gd`.

**Godot على لابتوب آخر:** بدل `var host := "127.0.0.1"` فـ `scripts/net/iot_client.gd` بالـ IP ديال اللابتوب لي فيه السيرفر، ولا شغل بـ `-- --host=192.168.1.20`. وحل الـ port 5000 فالـ Windows Firewall.

---

## 8. أسئلة محتملة من الأستاذ على الـ 3D

| السؤال | الجواب القصير |
|---|---|
| واش هادا فيديو ولا حقيقي؟ | حقيقي. شوف الـ log لتحت: كل سطر كيخرج ويدخل من الـ socket. نطفي السيرفر، الـ 3D كيولي offline. |
| علاش Godot ماشي هو السيرفر؟ | حيت فالـ IoT الأجهزة والواجهات كيتكونيكطاو لـ hub واحد. Godot غير واجهة زايدة، بحال تطبيق التيليفون. |
| كيفاش Godot كيقرا من الـ socket بلا ما يبلوكي اللعبة؟ | `StreamPeerTCP` non-blocking، كنديرو `poll()` كل frame وكنقراو غير البايتات لي وصلو. |
| كيفاش كتعرف فين كيسالي الميساج؟ | كل ميساج كيسالي بـ `\n`، كنجمعو فـ buffer وكنقطعو. |
| كيفاش كتعرف هاد ACK ديال أنهي أمر؟ | بالـ ID. `CMD|7` → `ACK|7`. |
| شنو كيوقع إلا تقطع الكونيكسيون؟ | كنبينو offline، كنرفضو الأوامر بـ `E_OFFLINE`، وكنعاودو نتكونيكطاو كل 2 ثواني. |
| علاش الباب ما كيتحلش ديريكت ملي كنورك؟ | حيت كنستناو الجواب ديال السيرفر. إلا رفض (`ERR`)، الباب كيبقى مسدود. الحالة عندها مصدر واحد. |
| واش Godot كيستعمل نفس الـ protocol؟ | إيه، حرف بحرف. `protocol.gd` هو نفس `protocol.py` ولكن بـ GDScript. |

---

## 9. تبديل الدار

- **من الـ editor:** حل `scenes/main.tscn`، بدل أي حاجة وسجل. ⚠️ ملي كتبدل فالـ editor، ما تعاودش تشغل الـ builder، حيت كيعاود يكتب `main.tscn` من الزيرو.
- **من الكود:** بدل الأرقام فـ `tools/build_house.gd` (كل حيط ولا جهاز عندو position بالمتر)، ومن بعد:
  ```
  godot --headless --path . res://tools/build_house.tscn
  ```
- **الموديلات:** الشخصية، الأثاث، الكوزينة، الطوموبيلات والزنقة كلهم من **KayKit ديال Kay Lousberg** (رخصة CC0، يعني فابور حتى للاستعمال التجاري). الرخص فـ `assets/*/LICENSE.txt`. إلا بغيتي شخصية واقعية أكثر، أي `.glb` فيه animations سميتهم `Idle`, `Walking_A`, `Running_A`, `Jump_Idle` كيخدم، غير بدل الملف فـ `_player()`.
- **exe ديال Windows:** Project → Export → Add "Windows Desktop" (أول مرة كيطلب يحمل الـ export templates) → Export Project.

---

## 10. الجرافيك

مشعلين: **SDFGI** (الضو كيرتد على الحيوط بحال الحقيقة)، **SSR** (انعكاسات فالأرض)، **SSAO/SSIL** (ظلال فالزوايا)، **Volumetric fog** (الضو ديال الزنقة كيبان فالهوا)، Glow، ظلال ناعمة، و tonemapper AgX. كلشي مضبوط لـ RTX 4060.

إلا الـ FPS نقص فشي PC ضعيف: حل `scenes/main.tscn` ← `WorldEnvironment` ← طفي `SDFGI` و `Volumetric Fog` أولا.

## 11. مشاكل معروفة

| المشكل | الحل |
|---|---|
| طحت من الأرض | ما بقاتش: الأرض دابا plane لا نهائي، وكاين حيوط مخفيين فالحاشية، وإلا طحت كترجع لبلاصة البداية. |
| "offline, reconnecting..." ديما | السيرفر ماشي شاعل، ولا port مختلف. شوف `port` فـ `iot_client.gd`. |
| `Address already in use` فالسيرفر | شي سيرفر آخر شاعل على 5000. سدو ولا استعمل `--port 5050` (وبدل حتى فـ Godot). |
| Windows كيسول على Firewall | ورك Allow (Private networks). |
| الماوس ما بقاش كيدور الكاميرا | كليكي فالشاشة باش يتشد الماوس عاوتاني. |

---

## 12. الكتالوج المشترك + الأجهزة الجداد (protocol v1.1، اقتراح)

**الفكرة الكبيرة:** كاين ملف واحد `shared/device_catalog.json` فيه كل جهاز، الأوامر ديالو، الـ parameters (رقم من شحال لشحال، ولا ليستة ديال الاختيارات)، والـ keys ديال الحالة. **تلاتة ديال البرامج كيقراوه:**

| شكون | كيفاش كيستعملو |
|---|---|
| التيليفون فـ Godot (`scripts/ui/phone.gd`) | كيبني الصفحات والأزرار أوتوماتيكيا |
| التيليكوموند بـ Tkinter (`python_remote/remote_tk.py`) | نفس الشي، بـ Python |
| التيست (`mock_server/test_catalog.py`) | كيتأكد بلي كل أمر فالكتالوج كيرجع ACK، وكل رقم برا الحدود كيرجع E_RANGE |

يعني **باش تزيد جهاز جديد:** زيد entry فالـ JSON، وclass صغيرة فالـ Python (handle + tick + state)، وإلا بغيتيه يبان فـ 3D، script صغير فـ `scripts/devices/`. والتيليكوموندات بجوج كيتبدلو بوحدهم. هادا جواب مزيان على سؤال "كيفاش النظام ديالكم extensible؟".

**التيليكوموند ديال Python:**
```
python python_remote/remote_tk.py
```
خاصو `python 3` مع tkinter (كاين ديجا فـ Windows). كيتكونيكطا بـ `HELLO|0|REMOTE:REGISTER:v1`، كيستعمل thread + `queue.Queue` + `after(100)` بحال لي فالدرس. حطو فالـ central app ديالكم ولا خليه بوحدو.

**الأجهزة الجداد (خاص الفريق يوافق عليهم، حيت كيزيدو على v1):**

| جهاز | أوامر | events | فـ 3D |
|---|---|---|---|
| `TV` | `ON`, `OFF`, `SET_CHANNEL:<1-9>`, `SET_VOLUME:<0-100>`, `SET_INPUT:<TV,CAMERA>` | — | الشاشة فالصالون، كل chaine عندها صورة متحركة |
| `CURTAIN` | `OPEN`, `CLOSE`, `SET_POSITION:<0-100>` | `MOVED` | الريدو ديال جوج شراجم فالصالون كيتحركو |
| `FRIDGE` | `SET_TEMP:<1-8>`, `SET_MODE:<NORMAL,ECO,FAST_COOL>`, `OPEN_DOOR`, `CLOSE_DOOR` | `DOOR_ALARM` (الباب محلول 10 ثواني) | الحرارة فوق الفريجيدير، ضو كيشعل ملي يتحل |
| `DOORBELL` | `RING`, `SNAPSHOT`, `SET_NIGHT_VISION:<ON,OFF,AUTO>` | `RING`, `SNAPSHOT` | الجرس حدا الباب، كيضوي ملي يصوني |
| `SPRINKLER` | `START:<1-30 دقيقة>`, `STOP` | `DONE` | الرشاش فالجردة، الما كيخرج وكيدور |

**Rules جداد فالـ mock:** `DOORBELL:RING` → كيشعل ضو الـ hall + الـ TV كتبدل للكاميرا ديال الباب (ملي شي واحد يصوني، كتشوفو فالتلفازة). `FRIDGE:DOOR_ALARM` → ضو الكوزينة كيولي حمر.

**Scenarios جداد:** `MOVIE` (الريدو كيتسد، الضو كينقص وكيولي زرق، TV على chaine 3، الكليما 23) و `GOOD_NIGHT`.

**Demo زوين:** برا الدار، ورك E على الجرس → `RING` → ضو الـ hall كيتشعل والتلفازة كتبدل لـ "DOOR CAMERA". من بعد Tab → Scenarios → Movie.

## 13. الزنقة والجردة

الطوموبيلات كيدوزو فالزنقة (`scripts/traffic.gd`)، بالليل كيشعلو الضواو ديالهم. الجردة فيها 60 ألف ديال العشبة كيتحركو مع الريح (`scripts/garden.gd`، MultiMesh يعني draw call واحد) وسياج أبيض.
