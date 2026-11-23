// One constants file: checklist wording, score component labels, UI strings.
// Checklist keys and English wording mirror backend/app/scoring/config.py
// verbatim. Never retype a key in a view.

export type Lang = "en" | "ar";

export interface ChecklistQuestion {
  key: string;
  en: string;
  // Arabic lives here only; backend/app/scoring/config.py mirrors the keys and
  // the English, and no endpoint serves this wording. Required, so a question
  // added without Arabic fails the build instead of rendering English in an
  // Arabic view.
  ar: string;
}

export const CHECKLIST_QUESTIONS: ChecklistQuestion[] = [
  {
    key: "router_admin_password_changed",
    en: "Router admin password changed from the factory default",
    ar: "تم تغيير كلمة مرور لوحة تحكم الراوتر عن الكلمة الافتراضية من المصنع",
  },
  {
    key: "wpa2_or_wpa3",
    en: "Network encryption is WPA2 or WPA3 (not WEP, not open)",
    ar: "تشفير الشبكة من نوع WPA2 أو WPA3 (نظامان حديثان للحماية)، وليس WEP (نظام قديم)، والشبكة ليست مفتوحة",
  },
  {
    key: "guest_network_separate",
    en: "Customers use a separate guest network, apart from business devices",
    ar: "يستخدم الزبائن شبكة ضيوف منفصلة عن أجهزة العمل",
  },
  {
    key: "firmware_updated_12m",
    en: "Router firmware updated in the last 12 months",
    ar: "تم تحديث برنامج التشغيل الداخلي للراوتر خلال آخر 12 شهرًا",
  },
  {
    key: "password_rotated_6m",
    en: "WiFi password changed in the last 6 months",
    ar: "تم تغيير كلمة مرور الواي فاي خلال آخر 6 أشهر",
  },
  {
    key: "router_physically_secured",
    en: "Router sits in a protected spot, not publicly reachable",
    ar: "الراوتر في مكان محمي، ولا يستطيع العامة الوصول إليه",
  },
  {
    key: "no_unmanaged_extenders",
    en: "All extenders, repeaters, or extra routers were set up by staff or a trusted technician",
    ar: "كل أجهزة تقوية الإشارة والراوترات الإضافية ركّبها الموظفون أو فني موثوق",
  },
  {
    key: "staff_share_password_in_person_only",
    en: "Staff share the WiFi password in person only (never posted or sent in chat)",
    ar: "الموظفون يشاركون كلمة مرور الواي فاي وجاهيًا فقط (لا تُعلَّق في مكان عام ولا تُرسل في المحادثات)",
  },
];

export const CHECKLIST_KEYS = CHECKLIST_QUESTIONS.map((question) => question.key);

// Keys and weights mirror WEIGHTS in backend/app/scoring/config.py.
export const SCORE_COMPONENTS = [
  { key: "monitoring_coverage", en: "Monitoring coverage", ar: "تغطية المراقبة", weight: 30 },
  { key: "alert_response", en: "Alert response", ar: "الاستجابة للتنبيهات", weight: 30 },
  { key: "network_hygiene", en: "Network hygiene", ar: "سلامة إعدادات الشبكة", weight: 15 },
  { key: "practices_checklist", en: "Practices checklist", ar: "قائمة الممارسات الآمنة", weight: 15 },
  { key: "threat_exposure", en: "Threat exposure", ar: "التعرض للتهديدات", weight: 10 },
];

export const SCORE_FLAGS: Record<string, { en: string; ar: string }> = {
  no_sensors_assigned: {
    en: "No sensors are assigned to this site",
    ar: "لا توجد أجهزة استشعار مرتبطة بهذا الموقع",
  },
  ssids_not_configured: {
    en: "The site's WiFi network names are not configured",
    ar: "أسماء شبكات الواي فاي للموقع غير مضبوطة",
  },
};

// Keys are the raw band values the API returns; display only.
export const SCORE_BANDS: Record<string, { en: string; ar: string }> = {
  good: { en: "Good", ar: "جيد" },
  fair: { en: "Fair", ar: "مقبول" },
  "needs attention": { en: "Needs attention", ar: "يحتاج إلى تحسين" },
};

const EN = {
  "nav.dashboard": "Dashboard",
  "nav.sites": "Sites",
  "nav.checklist": "Checklist",
  "nav.score": "Score",
  "nav.trust": "Trust page",
  "nav.settings": "Settings",
  "view.dashboard": "Security Dashboard",
  "view.sites": "Sites",
  "view.checklist": "WiFi safety checklist",
  "view.score": "ShieldScore",
  "view.trust": "Public trust page",
  "view.settings": "Settings",
  "common.loading": "Loading…",
  "common.retry": "Retry",
  "common.save": "Save",
  "common.create": "Create",
  "common.cancel": "Cancel",
  "common.remove": "Remove",
  "common.selectSite": "Select a site",
  "common.noSites": "No sites yet. Create one in Sites first.",
  "common.updated": "Updated",
  "sites.new": "New site",
  "sites.edit": "Edit site",
  "sites.sensors": "Sensors",
  "sites.assign": "Assign",
  "sites.unassign": "Unassign",
  "sites.normalized": "MAC addresses are stored upper-case and colon-separated.",
  "checklist.save": "Save checklist",
  "checklist.empty": "Nothing saved yet. Every unanswered question counts as no.",
  "score.noSnapshot": "No snapshot yet. The daily job writes one per site per day.",
  "score.history": "History",
  "score.components": "Components",
  "score.flags": "Flags",
  "trust.enroll": "Create trust link",
  "trust.rotate": "Rotate link",
  "trust.revoke": "Revoke",
  "trust.link": "Public link",
  "trust.languageNote": "The public page follows the site's primary language; it is rendered by the backend.",
  "settings.adminKey": "Admin key",
  "settings.saveKey": "Save key",
  "settings.clearKey": "Clear key",
  "settings.keyNote": "Stored in this tab's sessionStorage and sent as X-Admin-Key. It dies when the tab closes. Only enforced when the backend sets ADMIN_API_KEY.",
  "settings.saved": "Saved for this tab.",
  "app.switchLanguage": "Switch language",
  "dashboard.status.checking": "Checking",
  "dashboard.status.online": "Online",
  "dashboard.status.offline": "Offline",
  "dashboard.lastChecked": "Last checked:",
  "dashboard.connecting": "Connecting to the backend…",
  "dashboard.partialLoad": "Some data could not be loaded:",
  "dashboard.refreshNote": "Automatic refresh runs every 15 seconds.",
  "dashboard.fail.health": "backend health",
  "dashboard.fail.stats": "alert statistics",
  "dashboard.fail.sensors": "sensors",
  "dashboard.stat.totalAlerts": "Total Alerts (24h)",
  "dashboard.stat.highSeverity": "High Severity (24h)",
  "dashboard.stat.connectedSensors": "Connected Sensors",
  "dashboard.stat.backendApi": "Backend API",
  "dashboard.alerts.title": "Recent Security Alerts",
  "dashboard.alerts.loadFailed": "Could not load /alerts:",
  "dashboard.alerts.updateFailed": "Could not update alert:",
  "dashboard.alerts.loading": "Loading alerts…",
  "dashboard.alerts.empty": "No alerts have been returned by the backend.",
  "dashboard.alerts.suggestedAction": "Suggested action:",
  "dashboard.alerts.saving": "Saving…",
  "dashboard.alerts.acknowledge": "Acknowledge",
  "dashboard.alerts.resolve": "Mark resolved",
  "sensors.title": "Sensors",
  "sensors.loading": "Loading sensors…",
  "sensors.empty": "No sensors registered.",
  "sensors.noLocation": "No location",
  "sensors.lastSeen": "Last seen",
  "sensors.neverSeen": "Never seen",
  "frames.title": "Live Frame Activity",
  "frames.received": "frames received",
  "frames.connected": "stream connected",
  "frames.reconnecting": "reconnecting",
  "frames.lastFrame": "Last frame:",
  "frames.waiting": "Waiting for the first frame…",
  "score.score": "Score",
  "score.computed": "Computed",
  "score.window": "Window: {n} days",
  "score.historyEmpty": "No snapshots recorded yet.",
  "score.historyAria": "Score history",
  "checklist.rejected": "These keys are not part of the checklist:",
  "checklist.accepted": "Accepted keys:",
  "checklist.none": "none reported",
  "sites.siteId": "Site ID",
  "sites.field.businessName": "Business name",
  "sites.field.businessType": "Business type",
  "sites.field.ssids": "WiFi network names (comma separated)",
  "sites.field.accessPoints": "Known access points (MAC, comma separated)",
  "sites.field.routerModel": "Router model",
  "sites.field.primaryLanguage": "Primary language",
  "sites.language.en": "English",
  "sites.language.ar": "Arabic",
  "sites.field.notes": "Notes",
  "sites.sitePrefix": "Site:",
  "sites.unassigned": "Unassigned",
  "trust.revokeConfirm": "Revoke the public link? Anyone holding the old QR will get a 404.",
  "trust.qrAlt": "QR code for the public trust page",
  "trust.noLink": "This site has no public trust link yet.",
  "alert.status.new": "new",
  "alert.status.acknowledged": "acknowledged",
  "alert.status.resolved": "resolved",
  "alert.severity": "SEV {n}",
  "sensor.status.online": "online",
  "sensor.status.offline": "offline",
  "sensor.status.retired": "retired",
  "common.unknownError": "Unknown error",
  "common.adminKeyRejected": "admin key rejected",
};

// Arabic draft for Mohamed Ahmed's review. Typed against the English map's keys,
// so a UI string added without a translation is a build error rather than a
// silent English fallback.
const AR: Record<keyof typeof EN, string> = {
  "nav.dashboard": "لوحة التحكم",
  "nav.sites": "المواقع",
  "nav.checklist": "قائمة التحقق",
  "nav.score": "الدرجة",
  "nav.trust": "صفحة الثقة",
  "nav.settings": "الإعدادات",
  "view.dashboard": "لوحة الأمان",
  "view.sites": "المواقع",
  "view.checklist": "قائمة أمان الواي فاي",
  "view.score": "درجة الحماية",
  "view.trust": "صفحة الثقة العامة",
  "view.settings": "الإعدادات",
  "common.loading": "جارٍ التحميل…",
  "common.retry": "إعادة المحاولة",
  "common.save": "حفظ",
  "common.create": "إنشاء",
  "common.cancel": "إلغاء",
  "common.remove": "إزالة",
  "common.selectSite": "اختر موقعًا",
  "common.noSites": "لا توجد مواقع بعد. أنشئ موقعًا من صفحة المواقع أولًا.",
  "common.updated": "آخر تحديث",
  "sites.new": "موقع جديد",
  "sites.edit": "تعديل الموقع",
  "sites.sensors": "أجهزة الاستشعار",
  "sites.assign": "ربط",
  "sites.unassign": "فصل",
  "sites.normalized": "تُخزَّن عناوين MAC بحروف كبيرة ومفصولة بنقطتين رأسيتين (:).",
  "checklist.save": "حفظ القائمة",
  "checklist.empty": "لم يُحفظ شيء بعد. كل سؤال بلا إجابة يُحتسب «لا».",
  "score.noSnapshot": "لا توجد لقطة بعد. تُنشئ المهمة اليومية لقطة لكل موقع كل يوم.",
  "score.history": "السجل",
  "score.components": "المكوّنات",
  "score.flags": "ملاحظات",
  "trust.enroll": "إنشاء رابط ثقة",
  "trust.rotate": "تغيير الرابط",
  "trust.revoke": "إبطال الرابط",
  "trust.link": "الرابط العام",
  "trust.languageNote": "تتبع الصفحة العامة اللغة الأساسية للموقع، ويُنشئها الخادم.",
  "settings.adminKey": "مفتاح المدير",
  "settings.saveKey": "حفظ المفتاح",
  "settings.clearKey": "مسح المفتاح",
  "settings.keyNote":
    "يُخزَّن في ذاكرة هذه التبويبة ويُرسل ضمن X-Admin-Key. يزول عند إغلاق التبويبة. لا يُفعَّل إلا إذا ضبط الخادم ADMIN_API_KEY.",
  "settings.saved": "حُفظ لهذه التبويبة.",
  "app.switchLanguage": "تغيير اللغة",
  "dashboard.status.checking": "جارٍ الفحص",
  "dashboard.status.online": "متصل",
  "dashboard.status.offline": "غير متصل",
  "dashboard.lastChecked": "آخر فحص:",
  "dashboard.connecting": "جارٍ الاتصال بالخادم…",
  "dashboard.partialLoad": "تعذّر تحميل بعض البيانات:",
  "dashboard.refreshNote": "يتم التحديث تلقائيًا كل 15 ثانية.",
  "dashboard.fail.health": "حالة الخادم",
  "dashboard.fail.stats": "إحصاءات التنبيهات",
  "dashboard.fail.sensors": "أجهزة الاستشعار",
  "dashboard.stat.totalAlerts": "إجمالي التنبيهات (24 ساعة)",
  "dashboard.stat.highSeverity": "التنبيهات عالية الخطورة (24 ساعة)",
  "dashboard.stat.connectedSensors": "أجهزة الاستشعار المتصلة",
  "dashboard.stat.backendApi": "واجهة الخادم",
  "dashboard.alerts.title": "أحدث التنبيهات الأمنية",
  "dashboard.alerts.loadFailed": "تعذّر تحميل /alerts:",
  "dashboard.alerts.updateFailed": "تعذّر تحديث التنبيه:",
  "dashboard.alerts.loading": "جارٍ تحميل التنبيهات…",
  "dashboard.alerts.empty": "لم يصل أي تنبيه من الخادم.",
  "dashboard.alerts.suggestedAction": "الإجراء المقترح:",
  "dashboard.alerts.saving": "جارٍ الحفظ…",
  "dashboard.alerts.acknowledge": "تأكيد الاطلاع",
  "dashboard.alerts.resolve": "وضع علامة «تمت المعالجة»",
  "sensors.title": "أجهزة الاستشعار",
  "sensors.loading": "جارٍ تحميل أجهزة الاستشعار…",
  "sensors.empty": "لا توجد أجهزة استشعار مسجلة.",
  "sensors.noLocation": "دون موقع",
  "sensors.lastSeen": "آخر ظهور",
  "sensors.neverSeen": "لم يظهر بعد",
  "frames.title": "حركة البيانات الحية",
  "frames.received": "حزم مستلمة",
  "frames.connected": "البث متصل",
  "frames.reconnecting": "جارٍ إعادة الاتصال",
  "frames.lastFrame": "آخر حزمة:",
  "frames.waiting": "بانتظار أول حزمة…",
  "score.score": "الدرجة",
  "score.computed": "تاريخ الحساب",
  "score.window": "النافذة الزمنية: {n} أيام",
  "score.historyEmpty": "لا توجد لقطات مسجلة بعد.",
  "score.historyAria": "سجل الدرجات",
  "checklist.rejected": "هذه المفاتيح ليست ضمن قائمة التحقق:",
  "checklist.accepted": "المفاتيح المقبولة:",
  "checklist.none": "لا شيء",
  "sites.siteId": "معرّف الموقع",
  "sites.field.businessName": "اسم النشاط",
  "sites.field.businessType": "نوع النشاط",
  "sites.field.ssids": "أسماء شبكات الواي فاي (مفصولة بفواصل)",
  "sites.field.accessPoints": "نقاط الوصول المعروفة (عناوين MAC مفصولة بفواصل)",
  "sites.field.routerModel": "طراز الراوتر",
  "sites.field.primaryLanguage": "اللغة الأساسية",
  "sites.language.en": "الإنجليزية",
  "sites.language.ar": "العربية",
  "sites.field.notes": "ملاحظات",
  "sites.sitePrefix": "الموقع:",
  "sites.unassigned": "غير مرتبط",
  "trust.revokeConfirm": "هل تريد إبطال الرابط العام؟ أي شخص يحتفظ برمز QR القديم سيحصل على خطأ 404.",
  "trust.qrAlt": "رمز QR لصفحة الثقة العامة",
  "trust.noLink": "لا يوجد رابط ثقة عام لهذا الموقع بعد.",
  "alert.status.new": "جديد",
  "alert.status.acknowledged": "تم الاطلاع",
  "alert.status.resolved": "تمت المعالجة",
  "alert.severity": "خطورة {n}",
  "sensor.status.online": "متصل",
  "sensor.status.offline": "غير متصل",
  "sensor.status.retired": "مسحوب من الخدمة",
  "common.unknownError": "خطأ غير معروف",
  "common.adminKeyRejected": "مفتاح المدير مرفوض",
};

const STRINGS: Record<Lang, Record<string, string>> = {
  en: EN,
  ar: AR,
};

export function t(lang: Lang, key: string): string {
  return STRINGS[lang][key] ?? STRINGS.en[key] ?? key;
}

// A site with no business name is identified by its id, never by an empty
// string or the literal that a JSON null turns into in a careless template.
export function siteLabel(site: {
  site_id: string;
  business_name: string | null;
}): string {
  const name = site.business_name?.trim();
  return name ? name : site.site_id;
}

export function siteOptionLabel(site: {
  site_id: string;
  business_name: string | null;
}): string {
  const label = siteLabel(site);
  return label === site.site_id ? label : `${label} · ${site.site_id}`;
}

export function questionText(question: ChecklistQuestion, lang: Lang): string {
  return question[lang] ?? question.en;
}

export function componentLabel(
  component: { en: string; ar: string },
  lang: Lang,
): string {
  return component[lang] ?? component.en;
}

// Backend-supplied keys (flags, bands) have no entry in every language; an
// unknown key falls back to itself so a new backend value still renders.
export function mapLabel(
  labels: Record<string, { en: string; ar: string }>,
  key: string,
  lang: Lang,
): string {
  const entry = labels[key];
  return entry ? componentLabel(entry, lang) : key;
}
