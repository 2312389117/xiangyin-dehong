"""Offline recognition for Dehong-accented Mandarin. Takes mono 16 kHz PCM.
Adapted from the K3 desktop recognizer. No device, serial or GUI dependency.
"""

import re
from pathlib import Path
import numpy as np
import sherpa_onnx

PLACE = "德宏,德宏州,德宏傣族景颇族自治州,芒市,瑞丽,陇川,盈江,梁河,畹町,姐告,勐卯,遮放,章凤,弄岛,勐秀,景颇族,傣族"
WORK = "Python,GitHub,Codex,Claude,DeepSeek,ESP32,Mac mini,剪映,口播"


def speech_like(x):
    # Reject steady hiss and test tones before normalisation magnifies them.
    n = len(x) // 320
    if n < 15:
        return False
    segments = x[: n * 320].reshape(n, 320).astype(np.float64)
    levels = np.sqrt(np.mean(segments**2, axis=1))
    lo, hi = np.percentile(levels, [15, 90])
    if hi < 22 or hi < 1.23 * (lo + 1):
        return False
    spec = np.abs(np.fft.rfft(segments * np.hanning(320), axis=1)) ** 2
    voiced = spec[:, 2:77].sum(axis=1)
    total = spec.sum(axis=1) + 1e-6
    return (
        np.count_nonzero((levels >= max(16, hi * 0.17)) & (voiced / total > 0.54)) >= 4
    )


def cleanup(text):
    text = re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", text).strip()
    text = re.sub(r"(?i)</?asr_text>", "", text).strip()
    text = re.sub(r"(?i)(?:<\|[^<>]{1,35}\|>|</?sil>|(?<!\w)/sil\b)", "", text).strip()
    if not re.search(r"[\w\u3400-\u9fff]", text):
        return ""
    if re.fullmatch(r"[嗯啊呃哦唔哼，。！？、…!?,.\s]{1,12}", text):
        return ""
    if re.search(r"(.{2,10})\1{6}", text):
        return ""
    return text


# Town-level names from modood/Administrative-divisions-of-China, dist/streets.csv,
# rows beginning 5331 (2023 public statistical data). Only vocabulary, no location tracking.
from pypinyin import lazy_pinyin
from rapidfuzz.distance import DamerauLevenshtein as DL

TOWNS = "勐卯街道,畹町镇,弄岛镇,姐相镇,户育乡,勐秀乡,瑞丽农场,畹町农场,芒市勐焕街道,芒市镇,遮放镇,勐戛镇,芒海镇,风平镇,轩岗乡,江东乡,西山乡,中山乡,三台山德昂族乡,五岔路乡,芒市遮放农场,遮岛镇,芒东镇,勐养镇,平山乡,小厂乡,大厂乡,九保阿昌族乡,曩宋阿昌族乡,河西乡,平原镇,旧城镇,那邦镇,弄璋镇,盏西镇,卡场镇,昔马镇,太平镇,新城乡,油松岭乡,芒章乡,支那乡,苏典傈僳族乡,勐弄乡,铜壁关乡,盈江农场,章凤镇,陇把镇,景罕镇,城子镇,户撒阿昌族乡,护国乡,清平乡,王子树乡,勐约乡,陇川农场".split(
    ","
)


def short_name(name):
    name = (
        name.removeprefix("芒市") if name.startswith("芒市") and len(name) > 3 else name
    )
    return re.sub(r"(?:阿昌族|德昂族|傈僳族)?(?:镇|乡|街道|农场)$", "", name)


BASIC = tuple(
    dict.fromkeys(
        [
            "德宏",
            "芒市",
            "瑞丽",
            "陇川",
            "盈江",
            "梁河",
            "姐告",
            "畹町",
            *(short_name(k) for k in TOWNS),
        ]
    )
)


def sounds(v):
    return tuple(lazy_pinyin(v, errors="default"))


INDEX = {}
for word in BASIC:
    INDEX.setdefault(sounds(word), set()).add(word)
INDEX.setdefault(("wan", "ding"), set()).add("畹町")
LENGTHS = tuple(sorted({len(k) for k in BASIC}, reverse=True))
GEO_START = re.compile(
    r"(?:从|去往|去|回到|回|飞到|赶到|到达|抵达|到|路过|前往|途经|经过|开往|出发去|离开|飞往|来自|搬到|住在|云南|德宏州|芒市|瑞丽|陇川|盈江|梁河)$"
)
GEO_END = re.compile(
    r"^(?:州|县|镇|乡|街道|农场|口岸|机场|大桥|车站|高速|出发|旅游|市区|市政府|城区|这边|那边|的天气|天气|的酒店|的机票)"
)


def geo_candidates(t):
    # Only consider same-sound place names in an actual geographical context.
    # A plain sentence containing a homophone is left alone.
    anchors = len(
        {
            p
            for p in ("德宏", "芒市", "瑞丽", "陇川", "盈江", "梁河", "姐告", "畹町")
            if p in t
        }
    )
    i = 0
    while i < len(t) - 1:
        found = False
        for n in LENGTHS:
            w = t[i : i + n]
            if len(w) != n or not re.fullmatch(r"[\u3400-\u9fff]+", w):
                continue
            left, right = t[max(0, i - 6) : i], t[i + n : i + n + 8]
            suffix = bool(GEO_END.match(right))
            travel = bool(GEO_START.search(left))
            enum = bool(
                anchors >= 1
                and re.search("[、和与及到]$", left)
                and re.match(r"^(?:[、和与及县市，。！？]|$)", right)
            )
            if not (travel or suffix or enum):
                continue
            match = INDEX.get(sounds(w), ())
            if len(match) != 1:
                continue
            good = next(iter(match))
            if good == w:
                continue
            if w in {
                "两盒",
                "两和",
                "两合",
                "两河",
                "两核",
                "龙船",
                "童话",
                "风评",
                "眼力",
                "中山",
                "两何",
                "两呵",
            }:
                continue
            if w == "龙川" and (
                "广东" in t or "河源" in t or not (anchors or "云南" in t)
            ):
                continue
            if good not in {
                "德宏",
                "芒市",
                "瑞丽",
                "陇川",
                "盈江",
                "梁河",
                "姐告",
                "畹町",
                "遮放",
                "章凤",
                "勐卯",
            } and not (suffix or anchors):
                continue
            if not (
                suffix
                or enum
                or re.match(
                    r"^(?:[，。、！？\s]|$|到|出发|再去|去|回来|开车|回|吃饭|开会|克|住|玩|办事|走|有多远|还要|旅游|怎么走|坐车|坐飞机|需要|一趟|看一下)",
                    right,
                )
            ):
                continue
            if w in ("忙时", "锐利", "两河", "盈利", "忙事", "王氏") and not (
                suffix or anchors or right.startswith(("去", "到", "回"))
            ):
                continue
            yield i, i + n, good
            found = True
            i += n
            break
        if not found:
            i += 1


def geographic(t):
    spans = list(geo_candidates(t))
    for start, end, good in reversed(spans):
        t = t[:start] + good + t[end:]
    # Disambiguate a list conjunction immediately before the final place.
    t = re.sub(
        r"([、，])(?:合|河|和)(良河|凉河|梁河)(?=县|[。！？、，]|$)",
        lambda m: "和梁河" if ("盈江" in t or "陇川" in t) else m[0],
        t,
    )
    return t


def vocab_tools(t):
    # Keep paths, URLs, literal English and names separated from spelling edits.
    if not re.search(r"[\u3400-\u9fff]", t) or not re.search(
        r"软件|三维|建模|渲染|模型|打开|启动|运行|代码|项目|工具|插件|剪辑|脚本|动画|贴图|视频",
        t,
    ):
        return t
    if re.search(r"后缀|扩展名|文件名|链接|网址|拼写|英文单词|https?://|[/\\]", t):
        return t

    def correct(m):
        token = m[0]
        plain = token.lower()
        if plain in {
            "brand",
            "bland",
            "planet",
            "plan",
            "blend",
            "cloud",
            "code",
            "blends",
            "blended",
            "blending",
        }:
            return token
        choices = [
            dest
            for dest in ("Blender", "DeepSeek", "Claude", "Codex")
            if (
                len(plain) >= 5
                and plain[:2] == dest[:2].lower()
                and DL.distance(plain, dest.lower(), score_cutoff=1) <= 1
            )
        ]
        if len(choices) != 1:
            return token
        if choices[0] != "Blender" and plain not in {
            choices[0].lower(),
            "codeex",
            "cluade",
            "deepseak",
        }:
            return token
        return choices[0]

    return re.sub(r"(?<![A-Za-z0-9_.-])[A-Za-z]{5,10}(?![A-Za-z0-9_.-])", correct, t)


# Select name hints for direct address. Neither interjection is a replacement rule.
EXCLAIM = re.compile(r"^\s*(么么|麽麽|麦麦|买买|迈迈|卖卖)[，,、。！!？?\s]*")
PRAISE = re.compile(
    r"你.{0,6}(?:厉害|牛|真棒|棒了|太强|可以啊|能干|给力|聪明|真行|辛苦|真不错|做得好|真好)|谢谢你|多谢你|感谢你|辛苦了"
)
LITERAL_NAME = re.compile(
    r'外号|绰号|昵称|真名|小名|名字|我家|我朋友|我儿子|小狗|小猫|宠物|狗狗|同学|孩子|儿子|一只狗|这只狗|原话|原句|原文|原样|拼写|发音|读音|写成|识别成|叫做|叫作|说的是|这几个字|三个字|不要改|别改|[“”「」『』《》"‘’]'
)
CALL_END = re.compile(
    r"(?i)(?:狗蛋子|codex|code[\s-]+x|codyx|codeax|扣得克斯|扣德克斯)(?P<punct>[，。、！？?!.,…\s]*)$"
)
CODE_GUESS = re.compile(
    r"(?i)(?<![a-z])(?:co(?:dex|deax|dyx|tex|ntex|dax)|code\s*x|[寇扣口蔻](?:德|得|带|袋)?(?:x|克斯))(?![a-z])"
)


def address_text(text, in_codex=False):
    if LITERAL_NAME.search(text):
        return text
    end = CALL_END.search(text)
    if not end or (
        end.start() > 0
        and text[end.start() - 1].isascii()
        and text[end.start() - 1].isalnum()
    ):
        return text
    lead = text[: end.start()]
    if not PRAISE.search(lead) or not (EXCLAIM.match(lead) or in_codex):
        return text
    # Never create a name where there wasn't a trailing spoken word.
    if not re.search(
        r"(?:了|啊|呀|哦|棒|好|你|害|强|啦|行|力|能干|不错|真牛|聪明|辛苦)[，,。！!、\s]*$",
        lead,
    ):
        return text
    if not re.search(r"[，,。！!、\s]$", lead):
        lead += "，"
    return (
        lead
        + ("Codex" if text[end.start() :].startswith(("Codex", "CodeX")) else "codex")
        + end["punct"]
    )


def name_hint(first, short, in_codex):
    if LITERAL_NAME.search(first):
        return None
    if short and CODE_GUESS.search(first) and len(re.sub(r"\W", "", first)) <= 8:
        return "codex"
    if PRAISE.search(first) and (
        EXCLAIM.match(first) or in_codex or re.search(r"(?i)[a-z]{2,}|狗蛋子", first)
    ):
        lead = EXCLAIM.match(first)
        if lead and lead[1] in ("麦麦", "么么"):
            return lead[1] + ",codex"
        return "codex"
    lead = EXCLAIM.match(first)
    if (
        lead
        and lead[1] in ("麦麦", "么么")
        and not places_re.search(first)
        and not tools_re.search(first)
    ):
        return lead[1]
    if CODE_GUESS.search(first) and re.search(
        r"(?i)^(?:co\S{2,7}|[扣寇蔻口].{1,5})[，, ]*你", first
    ):
        return "codex"
    return None


# Disambiguate a spoken addressee by listening again. Do not replace Today,
# 聊一下, 妈妈 or 慢慢: every replacement reading must come from the signal.
LITERAL_TECH = re.compile(
    r"(?i)\b(?:audio|video|python|arm|media|import|ffmpeg)\b|编码|解码|解压|压缩|编解码|文件名|后缀|路径|扩展名|链接|网址|拼读|文件格式|[\\/]|模块|库函数|处理器|芯片|教材|单词|翻译|什么意思|歌词"
)
DIRECT_REQUEST = r"(?:请|帮|能不能|麻烦|你|给我|跟我|把|我们|看一下|来帮|打开|启动|运行|检查|查一下|生成|列出|写个|新建|看看|继续)"
JUST_NAME = re.compile(
    r"(?i)(?<![a-z0-9_.-])cod(?:ex|ecs|yx|ax|aux|[ae]克斯)(?![a-z0-9_-])"
)
CALL_PUNCT = r"[\s，。！？、：,:.?!…]*"
CALL_AFTER = re.compile("^" + CALL_PUNCT + DIRECT_REQUEST)
LIKELY_SOUND = re.compile(
    r"(?i)codecs?|codex|codax|codyx|codaux|cod[ae]克斯|code[\s-]*x|cortex|[扣考口靠高狗][的得德特台太袋才戴带个头蛋][是时词斯色死子测克x]|给我[太台带点][词色死]|[考靠]台(?=帮)|靠在(?=[，。！？!?.]|$)|狗蛋子"
)
REPEAT_SOUND = re.compile(
    r"^\s*(?:[么麽麦买卖迈慢曼妈麻马][，,、！!。\s]*[么麽麦买卖迈慢曼妈麻马]|没妈|么萌|麽萌|麻烦你)"
)


def guarded(t):
    return bool(LITERAL_NAME.search(t) or LITERAL_TECH.search(t))


def direct_spelling(t, here):
    if LITERAL_NAME.search(t):
        return t

    def convert(m):
        lead, tail = t[: m.start()], t[m.end() :]
        calling = not lead.strip() or PRAISE.search(lead)
        if not calling or not (here or EXCLAIM.match(lead)):
            return m[0]
        if not CALL_AFTER.match(tail) and not (
            PRAISE.search(lead) and re.fullmatch(CALL_PUNCT, tail)
        ):
            return m[0]
        if LITERAL_TECH.search(t):
            if not (
                here
                and not lead.strip()
                and re.match(r"^[，,、：\s]*帮我(?:写|编|创建|生成|开发)", tail)
            ):
                return m[0]
            if m[0].lower() == "codecs":
                return m[0]
        if (
            m[0].lower()
            in ("codecs", "codyx", "codax", "codaux", "coda克斯", "code克斯")
            or m[0] == "CodeX"
        ):
            return "Codex"
        return m[0]

    return JUST_NAME.sub(convert, t)


def call_context(first, text, here):
    if guarded(first) or guarded(text):
        return False
    # A clear literal date or family conversation must not acquire an assistant's name.
    if re.search(
        r"(?i)今天的英文|英文怎么|英文是|我妈|妈妈.{0,3}说|亲爱的妈妈|爸妈|爸比|家人|爸爸|妈妈节|母亲节",
        first + text,
    ):
        return False
    pair = bool(
        PRAISE.search(first)
        and PRAISE.search(text)
        and (REPEAT_SOUND.match(first) or REPEAT_SOUND.match(text))
    )
    for t in (first, text):
        if not (here or pair or EXCLAIM.match(t) or JUST_NAME.search(t)):
            continue
        p = PRAISE.search(t)
        if p:
            tail = t[p.end() :].lstrip("啊呀啦了哇哦，、。！？!?,. ")
            if not tail:
                continue
            if LIKELY_SOUND.search(tail[:9]) or re.match(
                r"(?i)(?:today|codyx|codax|[考靠口高]的?[Xx]|[考靠口高][才袋台特头])",
                tail,
            ):
                return True
            if REPEAT_SOUND.match(t) and re.search(r"(?i)[a-z]{2,}", tail[:8]):
                return True
        if here and (
            LIKELY_SOUND.match(t) or re.match(r"(?i)^(?:today|[oO]\s*x)[,，。！ ]", t)
        ):
            if re.search(DIRECT_REQUEST, t[:15]) or LIKELY_SOUND.match(t):
                return True
    return False


def listen_again(r, samples, first, text, here, secs):
    if secs > 12 or len(samples) > 240000 or not call_context(first, text, here):
        return None
    if re.search(
        r"(?i)^(?:codex|codecs)[，,、：\s]*" + DIRECT_REQUEST, text
    ) and not re.search("联下|联合|帮你和|同理|[跟帮]我聊", text):
        return None
    # Padding protects initial consonants. The short list is vocabulary only.
    intro = any(REPEAT_SOUND.match(t) and PRAISE.search(t) for t in (first, text))
    praise = bool(PRAISE.search(first) or PRAISE.search(text))
    hints = "么么,Codex" if intro or not praise else "Codex"
    long_turn = (
        not praise or max(len(re.sub(r"\W", "", q)) for q in (first, text)) >= 15
    )
    padded = np.pad(samples, (3200, 3200)) if long_turn else samples
    alt = transcribe(r, padded, hints)
    if not alt or echoed(alt, hints, secs) or guarded(alt):
        return None
    if "聊" in first and "聊" in text and "聊" not in alt:
        return None
    if "列" in first and "列" in text and "列" not in alt:
        return None
    if "麦麦" in first and "麦麦" in text and not alt.startswith("麦麦"):
        return None
    found = JUST_NAME.search(alt)
    if not found or len(JUST_NAME.findall(alt)) != 1:
        return None
    if (
        not intro
        and re.match(r"^(么么|麦麦)", alt)
        and not any(EXCLAIM.match(q) for q in (first, text))
    ):
        return None
    if not praise and found.start() > 0 and not alt[: found.start()].isspace():
        return None
    if PRAISE.search(first) or PRAISE.search(text):
        if not PRAISE.search(alt[: found.start()]):
            return None
    elif not CALL_AFTER.match(alt[found.end() :]):
        return None
    if re.search(r"(?i)^(?:么么|麦麦)[，、 ]+codex[。!！]?\s*$", alt):
        return None
    # At least one non-name phrase must also be present in an independent pass.
    cn = lambda w: re.sub(r"[^\u3400-\u9fff]", "", w)
    core = cn(alt)
    compared = tuple(cn(v) for v in (first, text))
    if not any(core[i : i + 3] in v for i in range(len(core) - 2) for v in compared):
        return None
    if len(core) < max(map(len, compared)) * 0.58:
        return None
    # For a repeated interjection keep the rest of the sentence intact. Only
    # accept a different opening if two readings agree about both addressee and
    # surrounding words. A lone '妈妈' without the name never triggers this.
    if (
        intro
        and long_turn
        and REPEAT_SOUND.match(alt)
        and not alt.startswith(("么么", "麦麦"))
        and (here or (PRAISE.search(first) and PRAISE.search(text)))
    ):
        peer = transcribe(r, samples, "么么,麦麦,Codex")
        if (
            peer.startswith(("么么", "麦麦"))
            and not guarded(peer)
            and len(JUST_NAME.findall(peer)) == 1
            and PRAISE.search(peer)
        ):
            a = cn(alt)
            b = cn(peer)
            if (
                a[:2] in ("慢慢", "买买", "妈妈", "曼曼", "迈迈")
                and len(a) > 6
                and DL.distance(a[2:], b[2:], score_cutoff=1) <= 1
            ):
                alt = REPEAT_SOUND.sub(lambda m: peer[:2], alt, count=1)
    return alt


def regional_phrases(text):
    # "克" can represent 去. Require a travel cue and a known local destination.
    # Keep measurements, quotations, software names and unrelated speech intact.
    text = re.sub(
        r"(^|[，。！、？\s]|我想|我们|明天|今天|后天|下午|早上|准备|打算|先|再|一起|从芒市|从瑞丽)克"
        r"(?=芒市|瑞丽|陇川|盈江|梁河|畹町|德宏|遮放|姐告|章凤|勐卯|忙市|瑞里)",
        r"\1去",
        text,
    )
    # The full airport name has less ambiguity than the isolated words.
    text = re.sub(r"德[红洪宏][忙盲芒][市氏]机场", "德宏芒市机场", text)
    text = re.sub(r"(?:瑞[里利丽]|锐利)(?:姐告|解告|姐高)口岸", "瑞丽姐告口岸", text)
    return text


def normalize(text, rules=(), in_codex=False):
    text = regional_phrases(text)
    if not any(before in text for before, _ in rules) and not literal_codec_hint(text):
        text = direct_spelling(address_text(text, in_codex), in_codex)
    text = format_tools(vocab_tools(geographic(text)))
    text = re.sub(
        r"((?:从|到|去|回|途经|经过|路过))碗丁(?=镇|街|[，。！？、\s]|$)",
        r"\1畹町",
        text,
    )
    text = re.sub(r"盈江[、，]河梁[、，]河(?=县|[，。！？、\s]|$)", "盈江和梁河", text)
    text = re.sub(
        r"((?:芒市|陇川|瑞丽|梁河|盈江|畹町))克(?=芒市|陇川|瑞丽|梁河|盈江|畹町|瑞里)",
        r"\1去",
        text,
    )
    text = re.sub(r"(芒市|陇川|梁河|盈江|畹町)去瑞里", r"\1去瑞丽", text)
    # Narrow fixes only in a travel/place-name or brand context.
    text = re.sub(
        r"((?:路过|去|途经|到|经过|芒市的?))遮坊(?=镇|街|村|坝|[，。！？、\s]|$)",
        r"\1遮放",
        text,
    )
    text = re.sub(r"遮放阵(?=[，。！？、\s]|$)", "遮放镇", text)
    text = re.sub(r"德[红洪]傣族景颇族自治州", "德宏傣族景颇族自治州", text)
    if rules:
        changes = dict(rules)
        text = re.sub(
            "|".join(map(re.escape, sorted(changes, key=len, reverse=True))),
            lambda m: changes[m[0]],
            text,
        )
    return text


def dictionary(raw):
    words = []
    rules = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.search(r"[\x00-\x1f\x7f\u2028\u2029,，]", line) or line.count("=") > 1:
            raise ValueError("每行一个词，纠错写成“错词=正确词”")
        pair = [k.strip() for k in line.split("=")]
        if any(len(k) > 24 or not k for k in pair):
            raise ValueError("每个词请用 1 至 24 个字符")
        if len(pair) == 2:
            if len(pair[0]) < 2:
                raise ValueError("要替换的错词至少两个字，避免误改整句")
            rules[pair[0]] = pair[1]
        words.append(pair[-1])
    if len(words) > 25 or len("".join(words)) > 160:
        raise ValueError("最多 25 个词，正确词合计不超过 160 字")
    return tuple(dict.fromkeys(words)), tuple(rules.items())


def features(x):
    if len(x) < 4800:
        return None
    x = x - np.mean(x)
    if not speech_like(x):
        return None
    scale = np.percentile(np.abs(x), 99.7)
    if scale < 45:
        return None
    return np.clip(x / max(300, scale * 1.3), -1, 1).astype(np.float32)


def transcribe(r, x, hints=None):
    st = r.create_stream()
    if hints is not None:
        st.set_option("hotwords", hints)
    st.accept_waveform(16000, x)
    r.decode_stream(st)
    return cleanup(st.result.text)


TECH = "Blender,blend," + WORK
tools_re = re.compile(
    r"软件|三维|渲染|建模|灯光|贴图|模型|动画|视频|剪辑|剪映|简映|口播|字幕|工程|脚本|指令|命令|打开|启动|插件|安装|导出|导入|工具|电脑|项目|代码|文件|布兰|布朗|不兰|[a-z]{2}",
    re.I,
)
places_re = re.compile(
    r"芒市|芒氏|瑞丽|瑞利|陇川|盈江|梁河|德宏|畹町|德洪|得洪|忙时|忙市|忙食|忙日|盲市|王氏|凉河|遮放|姐告|去往|出发|(?:(?:今天|明天|后天|下午|早上)?从.{1,8}(?:去|回|到|克|时刻))"
)


def echoed(t, hints, secs):
    if not t:
        return True
    if len(t) > max(18, secs * 18 + 12):
        return True
    if hints:
        compact = re.sub(r"\W", "", t).lower()
        words = [w.lower().replace(" ", "") for w in hints.split(",") if w]
        if any("".join(words[i : i + 4]) in compact for i in range(len(words) - 3)):
            return True
        if secs < 2 and sum(w in compact for w in words if len(w) > 2) >= 3:
            return True
        if re.search(r"(?i)\bblend\s+blender\b|\bblender\s+blend\b", t):
            return True
    return False


def format_tools(text):
    if re.search("保存成|保存为|另存|扩展名|后缀|文件名", text):
        text = re.sub(
            r"(?i)点\s*blend(?=\s*(?:格式|文件|后缀|扩展名|[，。！？]|$))",
            ".blend",
            text,
        )
    if re.fullmatch(r"(?i)\s*(?:blend(?:er)?|blender[儿尔])[\s.。!！?？]*", text):
        return "Blender"
    if not re.search(r"[\u3400-\u9fff]", text):
        return text
    text = re.sub(r"(?i)(?<![a-z0-9_.])blender(?![a-z0-9_])", "Blender", text)
    literal = re.search(
        r"扩展名|后缀|单词|拼写|小写|英文词|文件名|字母|原文|\.blend\b", text, re.I
    )
    if (
        not literal
        and re.search(r"[\u3400-\u9fff]", text)
        and (
            tools_re.search(re.sub(r"(?i)blend(?:er)?", "", text))
            or re.search(r"用|运行|学习|这个|界面|版本|里面|操作|说|教程|怎么", text)
        )
    ):
        text = re.sub(r"(?i)(?<![A-Za-z0-9_.])blend(?![A-Za-z0-9_])", "Blender", text)
        if re.search("软件|建模|三维|渲染|动画|贴图|材质|插件|模型", text):
            text = re.sub(
                r"布兰德尔|布兰得尔|布兰德儿|布兰德(?=软件|建模|渲染|里|中)",
                "Blender",
                text,
            )
    text = re.sub(r"(?<=[\u3400-\u9fff])Blender", " Blender", text)
    return re.sub(r"Blender(?=[\u3400-\u9fff])", "Blender ", text)


def recognize(r, x, words=()):
    samples = features(x)
    return "" if samples is None else transcribe(r, samples)


def literal_codec_hint(t):
    # A module name and an audio format are different contexts from an address.
    if not re.search(r"(?i)(?<![a-z])cod(?:e+[cx]?s?|ex|e*x|ac|ecx)(?![a-z])", t):
        return ""
    if re.search(r"(?i)模块|(?:py?thon|python)\s*的?\s*codecs?", t):
        return "Python,codecs"
    if re.search(r"编解码器|编码器|解码器|音频\s*[cC][oO]|[vV]ideo [cC]odecs?", t):
        return "Codecs,Python,FFmpeg"
    return ""


def selected_hints(first, tech, short, words, in_codex=False):
    special = name_hint(first, short, in_codex)
    geographic_input = bool(
        places_re.search(first)
        or re.search(
            "路过|途经|县城|州里|老家|开车去|开车到|回去|机场|口岸|从.{1,6}(?:到|去|回)|[去到回].{1,3}(?:镇|县|市|乡|村)",
            first,
        )
    )
    literal = literal_codec_hint(first)
    if literal:
        common = literal
    elif special:
        common = special
    elif geographic_input:
        common = PLACE
    elif short:
        common = (
            "Blender"
            if re.search(
                r"(?i)bl[eai]?n|lend|plan|^不[。.!]*$|布兰|布朗|布伦|不兰", first
            )
            else ""
        )
    elif tech:
        common = TECH
    else:
        common = ""
    hits = list(
        dict.fromkeys(
            [name for name in BASIC if name not in common and name in first]
            + [good for _, _, good in geo_candidates(first) if good not in common]
        )
    )
    prefix = tuple(words[:6]) + tuple(hits[:3])
    if words:
        low = first.lower()
        related = [
            w
            for w in words
            if w.lower() in low
            or (
                len(w) >= 3
                and len(w) <= 8
                and any(
                    sounds(w) == sounds(low[i : i + len(w)])
                    for i in range(len(low) - len(w) + 1)
                )
            )
        ]
        prefix = tuple(dict.fromkeys(related + hits[:3] + list(words[:6])))
    values = common.split(",") if common else []
    for w in prefix:
        if w in values:
            continue
        if len(",".join(values + [w]).encode()) <= 300:
            values.append(w)
    return ",".join(values)


def python_prompt(first, text):
    # Select technical vocabulary only with both an imperfect English reading
    # and a programming context. Never turn a P3 hardware model into Python.
    if not re.search(r"(?i)(?<![a-z])(?:p[y]?th[o]?n|pon|pison|kison)(?![a-z])", first):
        return False
    if not re.search(r"写|脚本|代码|程序|编程|运行|开发", first + text):
        return False
    if not re.search(r"(?i)(?<![a-z])p(?:三|3|[. ]*s|on|thon)(?![a-z])", text):
        return False
    return not re.search(
        r"设备|硬件|型号|主板|芯片|接口|相机|电路|扩展板|串口|引脚", first + text
    )


def reconcile_place(first, second):
    """Resolve one small place-name disagreement only with an independent regional anchor."""
    a, b = (geographic(regional_phrases(s)) for s in (first, second))
    if not a or not b or a == b:
        return second
    # Keep casing, words and punctuation from the stronger decoder.
    cleaned = lambda s: re.sub(r"[\s，。！？、,.!?；;]", "", s)
    aa, bb = cleaned(a), cleaned(b)
    if len(aa) != len(bb):
        return second
    for m in re.finditer(
        r"(姐告|畹町|瑞丽|盈江|陇川|芒市|梁河|德宏|遮放|章凤)(口岸|机场|车站|大桥|古镇|镇|县|市区)",
        aa,
    ):
        place = m[1]
        start = m.start()
        end = start + len(place)
        heard = bb[start:end]
        if heard in BASIC or not heard or heard == place:
            continue
        if aa[:start] != bb[:start] or aa[end:] != bb[end:]:
            continue
        if not any(
            w in aa[:start] + aa[m.end() :]
            for w in ("瑞丽", "芒市", "德宏", "陇川", "盈江", "梁河", "畹町", "姐告")
            if w != place
        ):
            continue
        if not re.fullmatch(r"[\u3400-\u9fff]{2}", heard):
            continue
        if not any(x == y for x, y in zip(sounds(place), sounds(heard))):
            continue
        if second.count(heard + m[2]) != 1:
            continue
        return second.replace(heard + m[2], place + m[2], 1)
    return second


def local_decode(models, x, words=(), in_codex=False):
    samples = features(x)
    if samples is None:
        return "", "德宏"
    r, quick = models
    first = transcribe(quick, samples)
    # A short preliminary pass selects the relevant vocabulary. It is not sent to the clipboard.
    levels = np.sqrt(
        np.mean(samples[: len(samples) // 320 * 320].reshape(-1, 320) ** 2, axis=1)
    )
    active = np.flatnonzero(levels > max(0.012, np.percentile(levels, 92) * 0.20))
    secs = (
        (active[-1] - active[0] + 1) * 0.02 if len(active) > 0 else len(samples) / 16000
    )
    short = secs < 1.55 and not PRAISE.search(first)
    tech = bool(tools_re.search(first) and not places_re.search(first))
    if short:
        samples = np.pad(samples, (2800, 2800))
    mode = "短词" if short else "中英" if tech else "德宏"
    hint = selected_hints(first, tech, short, words, in_codex)
    if not hint or hint in ("么么", "麦麦"):
        mode = "日常"
    elif "codex" in hint.split(","):
        mode = "称呼"
    t = transcribe(r, samples, hint)
    if (
        mode == "称呼"
        and PRAISE.search(t)
        and re.search(r"(?i)(?:cortex|codec|context|codax)[。.!！\s]*$", t)
        and not re.search(r"(?i)ARM|芯片|处理器|内核|解码|编码|上下文|程序|语言", t)
    ):
        # Compare a second reading only when the rest of the utterance agrees.
        alt = transcribe(r, samples, "么么,codex" if hint == "codex" else "codex")
        a = re.sub(r"(?i)[a-z\W_]+", "", alt)
        b = re.sub(r"(?i)[a-z\W_]+", "", t)
        if a == b and re.search(r"(?i)codex[。.!！\s]*$", alt):
            t = alt
    if (
        first.startswith(("麦麦", "么么"))
        and t.startswith(("外卖", "猫猫", "买卖"))
        and not re.search(
            r"订单|送餐|送到|配送|骑手|点餐|点了|包裹|生意|合同", first + t
        )
    ):
        # Resolve only a disagreement on the opening sound, with two independent readings.
        head = first[:2]
        hints = ",".join(
            [
                head,
                *[
                    name
                    for name in ("芒市", "瑞丽", "陇川", "梁河", "盈江", "畹町", "德宏")
                    if name in t or name in first or name in ("芒市", "瑞丽")
                ],
            ]
        )
        alt = transcribe(r, samples, hints)
        if alt.startswith(head) and re.sub(r"\W", "", alt[2:]) == re.sub(
            r"\W", "", t[2:]
        ):
            t = alt
    if (
        short
        and not hint
        and re.fullmatch(r"(?i)(?:bland|blend|blender|lent|lender)[。.!]*", t)
    ):
        other = transcribe(r, samples, "Blender")
        if re.fullmatch(r"(?i)blend(?:er)?[。.!]*", other):
            t = other
    if (
        not short
        and hint != PLACE
        and not tech
        and len(samples) < 220000
        and (
            places_re.search(t)
            or re.search("(?:去|回|到|从|在).{1,4}(?:市|县|镇|州|乡|机场|口岸)", t)
        )
    ):
        other = transcribe(r, samples, PLACE)
        if not echoed(other, PLACE, secs) and any(
            word in other
            for word in (
                "芒市",
                "瑞丽",
                "德宏",
                "盈江",
                "梁河",
                "陇川",
                "畹町",
                "遮放",
                "姐告",
            )
        ):
            t = other
            mode = "德宏"
    if short and re.fullmatch(r"(?i)blend(?:er)?[。.!]*", t):
        neutral = transcribe(r, samples, "")
        if re.fullmatch(r"(?i)(?:brand|plan|plane|brain|bread|blind)[。.!]*", neutral):
            t = neutral
    if echoed(t, hint, secs):
        t = transcribe(r, samples, "")
        if echoed(t, "", secs):
            t = ""
    if (
        short
        and not places_re.search(first)
        and (
            places_re.search(t)
            or re.fullmatch(r"(?:忙市|芒氏|瑞利|锐利|王氏|盲市)[。！.]*", t)
        )
    ):
        other = transcribe(r, samples, PLACE)
        if not echoed(other, PLACE, secs) and places_re.search(other):
            t = other
    if (
        not short
        and not tech
        and not literal_codec_hint(first)
        and mode != "称呼"
        and len(samples) < 220000
        and tools_re.search(t)
        and not places_re.search(t)
    ):
        alt = transcribe(r, samples, TECH)
        if not echoed(alt, TECH, secs) and re.search(
            r"Blender|blend\b|Python|Codex|Claude|ESP32|剪映|DeepSeek|GitHub|Mac mini",
            alt,
            re.I,
        ):
            t = alt
            mode = "中英"
    if not short and not words and len(samples) < 160000 and python_prompt(first, t):
        special = "Codex,Python" if JUST_NAME.match(t) else "Python"
        pytext = transcribe(r, samples, special)
        if re.search("(?i)python", pytext) and not echoed(pytext, special, secs):
            skeleton = lambda q: re.sub(r"(?i)p(?:三|3)|[^\u3400-\u9fff]", "", q)
            if skeleton(pytext) == skeleton(t) and bool(JUST_NAME.match(t)) == bool(
                JUST_NAME.match(pytext)
            ):
                t = pytext
    if (
        not short
        and not literal_codec_hint(first)
        and not places_re.search(t)
        and not any(
            w in t and w.lower() not in ("codex", "麦麦", "么么") for w in words
        )
    ):
        spoken = listen_again(r, samples, first, t, in_codex, secs)
        if spoken:
            t = spoken
            mode = "称呼"
    if short and not t and re.fullmatch(r"(?i)blend(?:er)?[。.!]*", first):
        t = first
    return reconcile_place(first, t), mode


class Engine:
    """One worker owns both models. Basic mode never downloads anything."""

    def __init__(self, model_dir):
        path = Path(model_dir)
        if not all((path / f).is_file() for f in ("model.int8.onnx", "tokens.txt")):
            raise FileNotFoundError("找不到基础模型。请完整解压后再打开。")
        self.fast = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(path / "model.int8.onnx"),
            tokens=str(path / "tokens.txt"),
            num_threads=4,
            use_itn=True,
            language="zh",
        )
        self.plus = None

    def enhance(self, folder):
        folder = Path(folder)
        self.plus = sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
            conv_frontend=str(folder / "conv_frontend.onnx"),
            encoder=str(folder / "encoder.int8.onnx"),
            decoder=str(folder / "decoder.int8.onnx"),
            tokenizer=str(folder / "tokenizer"),
            num_threads=4,
            max_total_len=512,
            max_new_tokens=170,
            hotwords=PLACE,
        )

    def run(self, pcm, vocab="", in_codex=False):
        words, rules = dictionary(vocab)
        data = np.asarray(pcm, dtype=np.float32).ravel()
        if not np.all(np.isfinite(data)):
            return "", "无效音频"
        if self.plus is not None and len(data) <= 320000:
            try:
                text, mode = local_decode((self.plus, self.fast), data, words, in_codex)
                mode = "增强 · " + mode
            except (ValueError, RuntimeError, OverflowError):
                text = recognize(self.fast, data)
                mode = "基础回退"
        else:
            mode = "基础" if self.plus is None else "长句 · 基础"
            text = recognize(self.fast, data)
        return normalize(cleanup(text), rules, in_codex).strip(), mode
