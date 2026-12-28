"""Central configuration for the event prompt builder.

Change preference/tuning values here instead of editing the implementation files.
"""

# Context extraction
DEFAULT_CONTEXT_FREEDOM_LEVEL = 5
ARABIC_CONTEXT_FREEDOM_INCREMENT = 1
CONTEXT_CHARS_PER_FREEDOM_LEVEL = 300

# Event extraction
DEFAULT_EVENT_COMPACT = False

# Prompt builder
DEFAULT_LANGUAGE = "en"
ARABIC_LANGUAGE = "ar"
ENGLISH_LANGUAGE = "en"

USER_PROMPT_TEMP = """Detected event:\n{event}\nEach event belongs to an incident that represents an aggregation of related events including the given event, the event context consists of the event's incident, other related incidents by either the incident keys or the severity of them, the context also includes a summary about the site we're monitoring, it may also contain additional notes, here's the event context, use it to provide a more specialized and useful alert:\n{context}\nExplain the detection event using the given 'alert' structure."""
USER_PROMPT_TEMP_NO_CONTEXT = """Detected event:\n{event}\nExplain the detection event using the given 'alert' structure."""

USER_PROMPT_TEMP_AR = """الحدث اللي اتكشف (البيانات بالإنجليزي):\n{event}\nكل حدث بيتبع incident، والـ incident دي تجميع لأحداث مرتبطة ببعض، وفيها الحدث ده. سياق الحدث بيتكوّن من الـ incident بتاعته، وincidents تانية مرتبطة بيها سواء بنفس الـ incident key أو بدرجة الخطورة، وكمان فيه ملخص عن الموقع اللي بنراقبه، وممكن يكون فيه ملاحظات إضافية. ده سياق الحدث (بالإنجليزي)، استخدمه عشان تكتب تنبيه أدق وأنفع:\n{context}\nاشرح الحدث باستخدام هيكل 'alert' المطلوب."""
USER_PROMPT_TEMP_NO_CONTEXT_AR = """الحدث اللي اتكشف (البيانات بالإنجليزي):\n{event}\nاشرح الحدث باستخدام هيكل 'alert' المطلوب."""

# System prompts
DEFAULT_PROMPT_LANGUAGE = "en"
PROMPTS_FILENAME = "prompts.json"

# Prompt writing space
PROMPT_WRITING_SPACE_FILENAME = "prompt_writing_space.txt"
PROMPT_FILE_KEYWORDS = {
    "language": "language: ",
    "prompt_id": "prompt_id: ",
    "prompt": "prompt:\n\n",
}

# Token counter
TOKENIZER_REPO_ID = "Qwen/Qwen3-0.6B"
TOKENIZER_FILENAME = "tokenizer.json"