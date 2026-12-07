# مراجعة مستقلة لآخر نسخة من Unified Intelligence Platform

**تاريخ المراجعة:** 2026-12-07  
**المصدر:** `unified-intelligence-platform-main(1).zip` المرفوع في المحادثة  
**نطاق المراجعة:** محتويات المستودع، تقارير التنفيذ والتدقيق، العقود، manifest، قاعدة البيانات والترحيلات، العاملون، التشغيل، الأمان، الاختبارات والواجهة.

## 1. الحكم التنفيذي

**تقدّم حقيقي في تنفيذ المرحلة الأولى، لكن التوجيه لم يُنفّذ بالكامل، والمنصة ليست جاهزة بعد لدمج مئات المشاريع أو تشغيل أدوات خارجية غير موثوقة.**

الوكيل أنجز مسارًا وظيفيًا محدودًا: تسجيل الدخول، المشاريع والصلاحيات، تسجيل أداة داخلية، إرسال مهمة إلى Redis، تنفيذها بواسطة عامل، حفظ النتيجة والمصدر (provenance)، ومحاولة الاستعادة عند فقدان العامل. هذا أوسع بكثير من الهيكل الأولي.

لكن هذا المسار لا يعني أن وحدات UIP كلها أصبحت عاملة. في النسخة الحالية يوجد **94 ملف Python من أصل 143 تحت `backend/app` ما زالت تحتوي `raise NotImplementedError`**. كما أن ملفات استيراد المشاريع وفهرسة المصادر والتحقق من manifests وفحص الأسرار ما زالت مواصفات نصية فقط.

## 2. ما تحققت منه مباشرة

| الفحص | النتيجة |
|---|---|
| ملفات ZIP | 289 ملفًا |
| ملفات Python تحت `backend/app` | 143 ملفًا |
| ملفات Python التي ما زالت تحتوي `NotImplementedError` | 94 ملفًا |
| ملفات manifests القابلة للتسجيل | manifest واحد فقط: `uip.demo.echo` |
| جداول ORM | 24 جدولًا |
| جداول migration الأولي | 24 جدولًا |
| اختبارات البنية | 6 ناجحة (`pytest tests/structural -q`) |
| ترجمة Python | `compileall` اكتمل بلا أخطاء نحوية |
| Compose YAML | أمكن تحليله، وفيه 7 خدمات |
| Docker socket | غير مركّب في الخدمات؛ إصلاح حقيقي مقارنة بالنسخة الأولية |
| فهرس الملفات | الاختبارات الهيكلية تؤكد تطابقه مع شجرة الملفات الحالية |

### ما تعذر إعادة تشغيله في بيئة المراجعة

- الاختبارات الكاملة: فشل جمع `tests/integration` لأن `asyncpg` غير مثبت في بيئة الفحص. ولا توجد PostgreSQL أو Redis محلية متاحة هنا.
- اختبارات وبناء الواجهة: محاولة `npm ci` انتهت بمهلة، وبعدها لم يتوفر `vitest` لتشغيل الاختبارات.
- Docker Compose: أداة Docker غير مثبتة في بيئة المراجعة، لذلك لم أعد بناء الصور أو تشغيل الخدمات.

تقرير الوكيل (`docs/implementation/PHASE_1_IMPLEMENTATION_REPORT.md`) يذكر 45 اختبار تكامل ناجحًا ثلاث مرات، وثلاثة اختبارات واجهة ناجحة، وتشغيل Compose لسبع خدمات. هذه نتائج **موثقة في تقرير الوكيل فقط**؛ لم أتمكن من إعادة إنتاجها في هذه البيئة، ولا توجد سجلات CI أو مخرجات تشغيل مرفقة داخل ZIP تتيح التحقق المستقل منها.

## 3. ما نُفّذ من العيوب التي حددها التدقيق السابق

| الموضوع | الحكم الحالي |
|---|---|
| عقود تنفيذ المهمة والنتيجة | **تحسن ملموس:** أضيفت `ProcessOutcome` و`RuntimeSpec` و`ResultEnvelope`، لكن لا تزال عقود workflow وأنواع أخرى غير منفذة. |
| Adapter تصريحي | **جزئي:** يوجد قالب args وparser تصريحي، لكن النوع المتاح `cli` فقط. |
| Manifest v2 | **نُفّذ جزئيًا:** أضيفت capabilities وtrust وresources وretry وhealth_check وadapter. لا يوجد سجل قدرات أو محرك اختيار أدوات. |
| تخزين المهام والاستعادة | **تحسن:** Redis Streams وleases وإعادة المحاولة بعد فقد العامل موجودة؛ هذا لا يساوي استعادة workflow متعدد الخطوات. |
| provenance للكيانات | **تحسن:** توجد جداول entity_provenance وrelationship_provenance وentity_revisions، لكن لا توجد سلسلة lineage كاملة لكل artifact أو خط معالجة. |
| Evidence chain | **جزئي:** يوجد جدول `evidence_custody` بحقول hash، لكن لا توجد API أو خدمة كتابة/تحقق متكاملة لسلسلة الحيازة. |
| Docker socket | **أُصلح:** لا يظهر socket ضمن mounts الحالية، ويوجد ADR-0015. |
| Dockerfile وCompose وworkers | **أُصلحت بنيويًا:** Dockerfile يبني من جذر المستودع، والعاملون موجودون في Compose. لم أتمكن من إعادة البناء بسبب غياب Docker. |
| الواجهة | **تحسن:** توجد 4 مسارات مفعّلة؛ 12 صفحة أخرى معروضة كعناصر معطلة عمدًا. |
| File map / architecture index | **أُعيد توليده:** اختبارات البنية الستة ناجحة. |
| CI | **لم يُنفّذ:** لا يوجد `.github/workflows` في النسخة. |

## 4. النقاط التي لا تزال تمنع اعتبار التوجيه مكتملًا

### أ. استيراد المشاريع والأدوات لم يبدأ فعليًا

- `sources/input-sources.md` ما زال يحتوي تعليقًا يطلب إدخال الروابط.
- `manifests/tools/` يحتوي أداة داخلية تجريبية واحدة فقط، وليست أداة OSINT خارجية.
- `collection/` يحتوي ملفات README للفئات، لا مستودعات الأدوات الأصلية.
- `scripts/import_tool.py` و`index_sources.py` و`validate_manifests.py` و`scan_secrets.py` تحتوي وصفًا نصيًا فقط، وليست أدوات تنفيذية.

إذًا لا توجد في هذه النسخة عملية قابلة للتشغيل تستوعب قائمة الروابط، وتستنسخ المستودعات مع تاريخها وsubmodules وLFS، وتتحقق من رخصها، وتنشئ manifests وتثبت الاعتماديات. كما لا يوجد ما يثبت دمج أي من قائمة الـ600 مشروع السابقة.

### ب. محرك workflows والموافقات البشرية غير موجود

- لا يوجد `manifests/schema/workflow.schema.json`.
- `backend/app/orchestration/workflow_engine.py` و`workflow_designer.py` ما زالا يرفعان `NotImplementedError`.
- حالات المهام الحالية هي: pending, queued, running, retrying, succeeded, failed, cancelled, timed_out. لا توجد awaiting_approval أو paused أو skipped.
- جدول `runs` وحقلا `run_id/step_id` و`checkpoint` تخزين تمهيدي؛ لا يوجد محرك DAG أو تنفيذ متوازٍ أو fan-out/fan-in أو resume لخطوات workflow.
- لا توجد approvals table أو واجهة قرار موافقة.

### ج. حدود إخراج العمليات لا تحد الذاكرة فعليًا

في `backend/app/runtime/base.py` (الأسطر 72–95) يستخدم التنفيذ `proc.communicate()` لقراءة stdout وstderr كاملين، ثم يطبق `max_output_bytes` بعد اكتمال القراءة. هذا يحد النص المحفوظ فقط، ولا يحد الذاكرة التي قد يستهلكها subprocess output قبل الاقتطاع. يلزم قراءة streaming محدودة مع الاستمرار في تفريغ/إسقاط البيانات الزائدة، واختبار يثبت عدم تضخم الذاكرة عند إخراج كبير.

### د. اختيار Python interpreter قد يتجاوز venv

`backend/app/runtime/python_runtime.py` (الأسطر 21–23) يرجع إلى `sys.executable` إذا لم يجد venv الخاص بالأداة. لكن `tool_isolation.check()` لا يفرض أن يكون fallback مسموحًا للأداة الداخلية فقط؛ بل يسمح لـ`trust=verified` كذلك. لذلك عبارة التعليق بأن fallback مقصور على الأدوات الداخلية لا يطابق الكود. يجب رفض تشغيل أداة تتطلب venv إذا لم يكن venv مثبتًا، بدل استخدام بيئة المنصة المشتركة.

### هـ. سياسة الشبكة لا تسجل الطلبات ولا تفرض allowlist

- `network_access_policies.decide()` يقرر allow/deny فقط.
- `network/network_request_logging.py` لا يزال stub ويرفع `NotImplementedError`.
- لا توجد مراجع كتابة فعلية إلى جدول `NetworkRequest`/`network_requests` في مسار التنفيذ.
- عند السماح بالإنترنت، `allow_egress=True` يفتح الشبكة دون enforcement لقائمة `declared_destinations`؛ لا يوجد egress proxy.

لذلك الوصف في docstring الخاص بـ`network_access_policies.py` بأن قرارات الحظر والتوجهات «تُسجل» ليس مدعومًا بالتنفيذ الحالي. الموجود فعليًا هو حظر وضع offline لأداة تتطلب الإنترنت، ومحاولة عزل الأدوات التي لا تحتاجه عبر network namespace.

### و. التشغيل المعزول محدود وليس sandbox قويًا

- حُذف Docker socket، وهذه خطوة أمنية مهمة.
- الأدوات `untrusted` وأدوات `container` تُرفض حاليًا، وهذا قرار صحيح إلى حين وجود runner مناسب.
- `process/venv/none` تسمح بالتشغيل للأدوات `builtin` و`verified` فقط، لكن هذا لا ينشئ حدود filesystem أو PID أو mount namespace؛ subprocess يعمل ضمن حاوية العامل وبهوية المستخدم نفسها.
- `seccomp=unconfined` مطبق عبر anchor مشترك على حاويات backend كلها (`docker-compose.yml` الأسطر 4–17)، وليس على العامل وحده. التقرير يقر بهذا التنازل، لكنه يظل تخفيفًا واسعًا لقيود seccomp.

لا ينبغي التعامل مع هذا المسار باعتباره عزلًا آمنًا لتشغيل أكواد خارجية غير موثوقة. يجب إبقاء رفض untrusted كما هو حتى يكتمل runner منفصل hardened.

### ز. إدارة الأسرار غير مكتملة من منظور المنتج

التشفير AES-256-GCM موجود، ودالة `resolve()` تسجل الوصول. لكن:

- لا توجد API route لإضافة/تعديل/حذف الأسرار أو ربطها بالمشاريع والأدوات.
- `put_secret()` لا تُستدعى من API أو CLI؛ تظهر في الاختبارات فقط.
- نموذج التخزين يجعل `name` فريدًا عالميًا، ولا يوجد scope واضح لكل مشروع/مستأجر أو صلاحيات دقيقة لكل أداة.
- `UIP_MASTER_KEY` موضوع في متغيرات البيئة المشتركة لكل خدمات backend من خلال anchor واحد، مع أن جميعها لا تحتاج بالضرورة إلى فك الأسرار.
- لا توجد آلية rotation/re-wrap حتى الآن.

التشفير موجود كطبقة منخفضة المستوى، لكن إدارة الأسرار الكاملة والصلاحيات ليست مكتملة.

### ح. سياسة retry لا تطابق manifest لكل الحالات

`retry_manager.should_retry()` يفحص `ErrorInfo.retryable`، لكن مسار انتهاء lease في `workers/scheduler_worker/main.py` يعيد المحاولة متى بقيت محاولات (`attempt < max_attempts`) دون قراءة `retry.retry_on` من manifest. بذلك قد تُعاد محاولة `worker_lost` حتى لو لم تكن ضمن سياسة retry المعلنة. يجب توحيد سياسة إعادة المحاولة في مكان واحد وتغطية worker_lost باختبار للسياسة.

### ط. الوثائق متعارضة مع حالة التنفيذ

- `README.md` السطر 3 يقول إنه لا توجد أي ميزات وظيفية، بينما التقرير الجديد يصف API وعمالًا وتنفيذًا فعليًا.
- `docs/architecture/IMPLEMENTATION_ROADMAP.md` ما زال يضع API/auth في المرحلة 2 وtool workers في المرحلة 3، رغم أن هذه الأشياء أُضيفت في تقرير المرحلة الأولى.
- `docs/audit/ARCHITECTURE_AUDIT.md` تقرير قديم يذكر أن pytest غير مثبت، وأنه لا توجد اختبارات تكامل، وأن Docker socket مركب، وأن frontend غير موجود، وأن 240 ملفًا فقط في النطاق. هذه العبارات لا تمثل النسخة الحالية؛ بعضها أصلح وبعضها تجاوزته تغييرات لاحقة.

يلزم إصدار مراجعة delta محدثة أو وسم التدقيق القديم صراحة بأنه **تدقيق baseline قبل تنفيذ Phase 1**، وإعادة كتابة README وroadmap وفق الحالة الحقيقية.

## 5. ما يمكن اعتباره منجزًا الآن

1. هيكل حزم UIP مع file map وarchitecture index.
2. عقد manifest v2 والتحقق منه، مع adapter CLI تصريحي محدود.
3. API أساسية للمصادقة والمستخدمين والمشاريع والحالات والتحقيقات والأدوات والمهام.
4. PostgreSQL ORM + migration أولي بـ24 جدولًا.
5. Redis queue + worker + scheduler + leases + retry/recovery للمهام الفردية.
6. تنفيذ subprocess دون shell، مع timeout وCPU/memory/file-descriptor limits، ومحاولة عزل الشبكة للمهام التي لا تحتاجها.
7. حفظ raw results وprovenance وربط كيانات من نوع entity.*.
8. سجل تدقيق hash-chained.
9. واجهة أولية بأربع صفحات وظيفية.

هذه مكونات Phase 1 أولية، وليست كل أنظمة الاستخبارات والتحليل الجنائي والتكامل التي يصفها الهيكل المعماري.

## 6. الأولويات قبل استيراد أدوات خارجية

1. **إصلاح حدود التنفيذ أولًا:** إخراج bounded streaming، رفض fallback إلى Python system interpreter عندما تكون venv مطلوبة، مراجعة صلاحيات subprocess، واستبدال `seccomp=unconfined` بملف مخصص مختبر.
2. **إكمال الشفافية الشبكية:** egress proxy/allowlist فعلية، وتسجيل requests المرصودة والقرارات في `network_requests`، مع اختبار منع الاتصال خارج القائمة.
3. **إكمال إدارة الأسرار:** API أو CLI آمن للإدارة، scope للمشروع والأداة، least privilege لمتغيرات master key، واختبارات عزل الوصول.
4. **إكمال عقود workflow:** workflow schema، DAG engine، step states/checkpoints/resume، failure policy، approvals، واختبارات crash/recovery للـworkflow.
5. **استيراد المصادر:** تنفيذ scripts الفعلية، تعبئة source index بقائمة المصادر، التحقق من كل license، حفظ upstream كما هو مع git history وsubmodules/LFS، وإنشاء manifests ثم تثبيت الأدوات في بيئات منفصلة.
6. **توسيع التوافق:** runtimes/adapters اللازمة، typed IO registry، capability selection، health checks الحقيقية، وresource scheduling بما في ذلك max_parallel.
7. **حوكمة الجودة:** CI يبني backend/frontend ويشغّل الاختبارات، وإرفاق logs وملخص نتائج reproducible. لا يوصف أي مكوّن بأنه implemented قبل وجود test يثبت سلوكه.
8. **تحديث الوثائق:** README والroadmap وتقرير التدقيق كي لا تتعارض الحالة المعلنة مع الكود.

## 7. الخلاصة

**التوجيه نُفّذ جزئيًا وبشكل مفيد في Phase 1، لكنه لا يثبت جاهزية UIP لاستيعاب الـ600 مشروع وتشغيلها.** أهم ما اكتمل هو البنية التشغيلية لمسار مهمة واحد مع تخزين النتائج والصلاحيات. أهم ما لم يكتمل هو استيراد الأدوات، workflow engine والموافقات، العزل القوي، فرض ومراقبة egress، إدارة الأسرار كاملة، وتوسيع runtimes/adapters.

لا أوصي ببدء استيراد وتشغيل أكواد مشاريع خارجية واسعة النطاق قبل معالجة أولويات التنفيذ والعزل أعلاه. يمكن البدء بالتوازي في إعداد فهرس المصادر ومراجعة الرخص، لكن دون السماح بتشغيل تلك الأدوات في بيئة العامل الحالية.
