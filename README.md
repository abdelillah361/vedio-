# Text-to-Cinema

مشروع مفتوح المصدر لبناء خط إنتاج يحوّل وصف المشاهد المنظّم إلى مشاهد ثلاثية الأبعاد ثم إلى فيديو باستخدام Blender.

 > **الحالة الحالية:** تم اختبار بناء مشهد Blender وإنتاج MP4 فعلياً عبر GitHub Actions. الجودة الحالية تجريبية ومنخفضة؛ لا يمثل ذلك بعد مولّداً سينمائياً مكتملاً.

## الفكرة

يكتب المستخدم وصف المشهد في ملف JSON (يدوياً أو بمساعدة أي أداة خارجية يختارها). يتحقق Text-to-Cinema من صحة البيانات، ثم يبني المشهد ويحركه ويرسل Blender لتصييره إلى فيديو MP4.

لا يتطلب قلب المشروع اشتراكاً أو API ذكاء اصطناعي مدفوعاً.

## ما يدعمه v0.1

- إصدار موحّد للغة المشاهد: `0.1`.
- مشهد بعنوان ومدة ومعدل إطارات.
- خلفية وكاميرا منظور.
- أجسام أولية: مكعب، كرة، أسطوانة، مستوى، مخروط، حلقة، ومجسم Monkey للاختبار، مع استيراد نماذج GLB محلية.
- تحريك الكاميرا نفسها عبر الهدف الخاص `camera` بحركات انتقال ودوران.
- ربط الأجسام بعلاقات أب/ابن، وإنشاء هياكل Armature عامة، وربط المجسمات بأوزان عظام تلقائية، وتحريك العظام.
- خامات PBR أساسية: اللون والمعدنية والخشونة، مع لون وقوة انبعاث ضوئي اختيارية.
- عمق مجال للكاميرا عبر مسافة التركيز وفتحة العدسة.
- تحكم في قوة إضاءة العالم (World Strength).
- أفعال تحويل بسيطة: تحريك، تدوير، وتغيير مقياس.
- إضاءة من نوع Area وPoint وSun.
- التحقق من المعرفات الفريدة والمراجع والأرقام والمدد.
- واجهة سطر أوامر واختبارات دون اعتماديات تشغيل خارجية.

## المتطلبات

- Python 3.10 أو أحدث.
- لا تحتاج مكتبة خارجية لتشغيل المدقق.

## التشغيل

من مجلد المشروع:

```bash
python -m text_to_cinema.cli validate examples/first_scene.json
```

أو بعد تثبيت المشروع:

```bash
python -m pip install -e .
text-to-cinema validate examples/first_scene.json
```

لتشغيل الاختبارات:

```bash
python -m unittest discover -s tests -v
```

## بناء مشهد Blender وتصدير MP4

يتطلب هذا المسار تثبيت Blender محلياً، إضافة إلى Python 3.10 أو أحدث. بعد تثبيت المشروع:

```bash
text-to-cinema build examples/first_scene.json --output output/first_scene.blend
```

لتصيير الحركة إلى فيديو MP4 بترميز H.264:

```bash
text-to-cinema render examples/first_scene.json --output output/first_scene.mp4
```

لإنتاج معاينة صغيرة بدقة 320×180، وهي أسرع على الأجهزة التي لا تملك بطاقة رسومية قوية:

```bash
text-to-cinema render examples/camera_move_scene.json --preview --output output/preview.mp4
```

المشهد القصير `examples/preview_scene.json` مدته ثانية واحدة ومعدل عرضه 8 إطارات/ثانية لتجربة سريعة. التصيير العادي مضبوط حالياً على 960×540 باستخدام Cycles على CPU (64 عينة)، والمعاينة تستخدم 32 عينة لتقليل التشويش. المعاينة لا تمثل جودة الإنتاج النهائية.

يمكن تحديد مسار Blender عند عدم إضافته إلى PATH:

```bash
text-to-cinema render examples/first_scene.json --blender /path/to/blender --output output/first_scene.mp4
```

أثناء التصيير، يحفظ المحرك أيضاً ملف مشهد Blender بجانب ملف الفيديو. يتطلب مسار التصدير وجود Blender وFFmpeg في PATH. قد يستغرق التصيير وقتاً بحسب الجهاز وإعدادات Blender.

## إنشاء فيديو من عدة لقطات

يمكن تجميع مشاهد منفصلة في مشروع واحد مع ترتيبها بقطع مباشر بين اللقطات:

```bash
text-to-cinema validate-project examples/first_project.json
text-to-cinema render-project examples/first_project.json --output output/project.mp4
```

لإنشاء معاينة منخفضة الدقة:

```bash
text-to-cinema render-project examples/first_project.json --preview --output output/project_preview.mp4
```

ملف المشروع يحدد ترتيب اللقطات وملفات المشاهد المرتبطة بها. يجب أن تستخدم جميع اللقطات معدل الإطارات نفسه. يدعم الإصدار الحالي القطع المباشر والانتقال التدريجي (Crossfade) بين اللقطات عبر FFmpeg. الصوت والمزج الصوتي لم يضافا بعد.

## الملفات الأساسية

- `docs/architecture.md`: معمارية المشروع وخطة الإصدارات.
- `docs/scene-language.md`: شرح صيغة المشاهد v0.1.
- `scene_language/schema.json`: مخطط JSON للمحررات والأدوات.
- `text_to_cinema/validator.py`: مدقق المشاهد.
- `text_to_cinema/project.py`: مدقق ملفات المشاريع متعددة اللقطات.
- `examples/first_scene.json`: أول مشهد تجريبي.
- `examples/camera_move_scene.json`: مثال لتحريك الكاميرا أثناء المشهد.
- `examples/assembled_character.json`: شخصية اختبار مع Armature وعظام مترابطة وحركة دوران لذراع.
- نماذج GLB: ضع ملف `.glb` بجانب ملف المشهد، ثم استخدم `shape: "glb"` و`asset_path` للإشارة إليه.
- `examples/first_project.json`: مثال لتجميع لقطتين في فيديو واحد.
- `examples/cinematic_focus_scene.json`: مثال لعمق المجال والخامة المضيئة وتتبع الكاميرا لهدف متحرك.
- `tests/test_validator.py`: اختبارات المدقق.

## خارطة الطريق

1. **المكتمل والمختبر:** لغة المشاهد، التحقق، بناء Blender، تحريك الأجسام والكاميرا، تصيير MP4، وتجميع لقطات بقطع مباشر وانتقال Crossfade.
2. **المكتمل في هذه المرحلة:** إنشاء هياكل Armature عامة بعظام مترابطة وتحريك دوران العظام؛ جرى تنفيذ أوزان تلقائية بالمسافة إلى قطع العظام مع اختبار تشوه الرؤوس فعلياً؛ الأوزان اليدوية المتقدمة ما زالت لاحقاً. تمت إضافة مكتبة مقاطع حركة قابلة لإعادة الاستخدام مع تكرار سلس.
3. **التالي:** تحسين جودة الأوزان والتشوه عند المفاصل، وإضافة مكتبة حركات أوسع وأدوات تحريرها.
4. **لاحقاً:** انتقالات بين اللقطات، مسارات كاميرا، صوت ومزامنة، ومونتاج نهائي.
5. **الهدف طويل المدى:** تحويل أوصاف نصية أكثر حرية إلى مشاهد قابلة للتنفيذ، مع بقاء محرك التصيير مستقلاً عن أي API مدفوع.

## توليد مشهد من وصف نصي بذكاء اصطناعي محلي

أضيف مسار اختياري يستخدم نموذجاً محلياً عبر Ollama لتحويل الوصف العربي أو الإنجليزي إلى ملف مشهد JSON. لا يحتاج هذا المسار إلى مفتاح API أو خدمة ذكاء اصطناعي مدفوعة.

### تشغيله على جهازك

1. ثبّت Ollama وشغّل خادم Ollama.
2. نزّل النموذج الافتراضي:
   ```bash
   ollama pull qwen2.5:1.5b
   ```
3. ثبّت Text-to-Cinema ثم اطلب إنشاء المشهد وتصوير معاينة:
   ```bash
   python -m pip install -e .
   text-to-cinema generate "A small medieval village at sunrise, with a slow camera move" --render --preview
   ```

يحفظ الأمر JSON في `output/generated_scene.json` والفيديو في `output/generated_scene.mp4`. يمكن تغيير النموذج والخادم ومكان الحفظ باستخدام الخيارات `--model` و`--host` و`--output` و`--video-output`. ويمكن فصل المرحلتين: احذف `--render` لإنشاء JSON فقط، ثم استخدم أمر `render` بعد مراجعته.

### تشغيله من GitHub باستخدام DeepSeek أو Kimi

أصبح سير عمل GitHub Actions يستخدم واجهة API سحابية بدل تنزيل نموذج محلي عبر Ollama. هذا يقلل اعتماد التوليد على ذاكرة ومعالج عامل GitHub، ويتيح اختيار أحد النموذجين:

- **DeepSeek Flash:** المعرّف الرسمي الحالي هو deepseek-flash، ويقبل الصور ويدعم JSON واستدعاء الأدوات. هذا هو الاختيار الافتراضي الأقل تكلفة.
- **Kimi K3.1 Pro:** النموذج الحالي من Kimi الموجّه للبرمجة والاستدلال المكاني والنمذجة ثلاثية الأبعاد. اختره للمشاهد والطلبات الأكثر تعقيداً. لا تستخدم Kimi K2.5 في إعداد جديد؛ تصنفه منصة Kimi نموذجاً متقاعداً.

#### إعداد مفاتيح API مرة واحدة

1. افتح **Settings** في مستودع GitHub.
2. ادخل إلى **Secrets and variables → Actions**.
3. أضف المفتاح باسم DEEPSEEK_API_KEY من حساب DeepSeek، أو MOONSHOT_API_KEY من منصة Kimi. لا تضع المفتاح في ملف داخل المستودع ولا ترسله في المحادثات.
4. من تبويب **Actions** اختر **AI Blender Scene** ثم **Run workflow**.
5. اكتب وصف المشهد واختر deepseek أو kimi. بعد انتهاء التشغيل نزّل Artifact باسم ai-blender-scene-result.

تُحاسب واجهات API حسب الاستخدام وليست مجانية بالكامل. صفحة DeepSeek الرسمية تعرض سعراً أساسياً خارج أوقات الذروة قدره 0.15 دولار لكل مليون رمز إدخال و0.60 دولار لكل مليون رمز إخراج لنموذج Flash، مع اختلاف السعر في أوقات الذروة. منصة Kimi تعرض سعراً أعلى لـ K3.1 Pro قدره 2 دولار للإدخال و10 دولارات للإخراج لكل مليون رمز، وتتطلب تفعيل النموذج بعد شحن رصيد. راجع صفحات الأسعار قبل الاستخدام لأن الأسعار قد تتغير.

#### التشغيل المحلي المجاني ما زال متاحاً

إذا كنت لا تريد استخدام API مدفوع، احتفظ بخيار Ollama على جهازك:
1. ثبّت Ollama وشغّل خادمه.
2. نزّل النموذج المحلي، مثلاً qwen2.5:1.5b.
3. شغّل الأمر:
   \`\`\`bash
   text-to-cinema generate "A small medieval village at sunrise" --provider ollama --render --preview
   \`\`\`

التشغيل المحلي لا يفرض رسوماً لكل رمز، لكنه يعتمد على قدرة جهازك وحجم النموذج. لا يشغّل GitHub Actions هذا المسار المحلي في سير العمل السحابي الجديد.

### حدود الأمان والجودة

النموذج ينتج بيانات JSON فقط. يمر الناتج على المدقق الحتمي، ويمكن إعادة طلب تصحيح أخطاء التحقق مرة واحدة، ولا تُنفّذ شيفرات Python أو أوامر نظام قادمة من النموذج. هذه بداية عملية للتحويل من النص إلى مشهد Blender، وليست بعد مولّداً سينمائياً كاملاً.

## مبدأ الأمان

ملف JSON بيانات فقط. لا ينفّذ المشروع شيفرات Python أو أوامر مضمنة داخل وصف المشهد. يجب التحقق من المدخلات قبل أي عملية بناء أو تصيير.

## المساهمة

المساهمات مرحب بها، خصوصاً في توسيع لغة المشاهد مع الحفاظ على توافق الإصدارات والاختبارات.


### Rigid bone attachments

Objects may use `attach_to: "rig_id.bone_id"` to follow an armature bone as a rigid part. An armature may use `parent_id` to follow a scene object. This is useful for assembled parts such as heads, limbs, props, and mechanical components. It preserves the initial world transform. This is rigid parenting for props or rigid parts. Mesh deformation is handled separately by the automatic skinning system described below.


### Automatic mesh skinning

Add a `skin` object to a mesh scene object to create vertex groups and an Armature modifier automatically:

```json
"skin": { "armature_id": "humanoid", "max_influences": 4, "falloff": 2.0 }
```

The current deterministic method ranks deform bones by distance from each vertex to the bone segment, keeps up to `max_influences` (1–8), and normalizes the weights. It supports primitive meshes and mesh children inside imported GLB objects. This is a usable automatic starting point, not artist-quality weight painting; difficult joints, unusual topology, and complex rigs may need authored weights and visual adjustment.


### Reusable motion clips

A scene can define reusable `motion_clips` and place them on a rig with `motion_instances`. Each track targets a bone and contains time-stamped transform vectors. Instances support speed adjustment, repetition, source-to-target bone mapping, and optional per-bone `rotation_offsets_degrees`. These offsets are composed with source rotations as quaternions, allowing manual calibration of differing local bone orientations. This is not automatic anatomical retargeting: proportions, joint correspondence, and arbitrary skeleton differences still require additional work. A repeated clip must start and end at the same value on every track, and the full playback must fit inside the scene duration.

```json
"motion_clips": [{
  "id": "arm_wave",
  "duration_seconds": 1.5,
  "interpolation": "ease_in_out",
  "tracks": [{
    "bone_id": "left_upper_arm",
    "type": "rotate",
    "keyframes": [
      {"time_seconds": 0, "value": [0, 0, 0]},
      {"time_seconds": 0.75, "value": [0, 0, 20]},
      {"time_seconds": 1.5, "value": [0, 0, 0]}
    ]
  }]
}],
"motion_instances": [{
  "id": "wave_twice",
  "clip_id": "arm_wave",
  "rig_id": "humanoid",
  "start_seconds": 0,
  "bone_map": {"left_upper_arm": "arm_L"},
  "speed": 1,
  "repeat_count": 2
}]
```

The example character uses this system to play a two-cycle arm wave. Clips are JSON data; no paid AI service is required.
