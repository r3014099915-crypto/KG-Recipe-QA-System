# app/nlu/step1_parser.py
import json
import re
from pydantic import ValidationError
from app.nlu.step1_schema import Step1Parse

# ====== config ======

_LIST_FIELDS = [
    "include_ingredients",
    "exclude_ingredients",
    "taste",
    "taste_neg",
    "craft",
    "difficulty",
    "efficacy",
    "cuisine",
]

_NEG_TRIGGERS = ["不要", "不放", "不吃", "忌口", "过敏", "不能吃", "别放", "去掉", "不加"]

_TASTE_NEG_KEYWORDS = ["辣", "甜", "酸", "苦", "麻"]

# 难度白名单（按你给的集合 + 常见）
_ALLOWED_DIFFICULTY = {"简单", "普通", "高级", "未知", "神级"}

# 菜系白名单（按你给的集合）
_ALLOWED_CUISINE = {
    "北京菜", "川菜", "东北菜", "鄂菜", "贵州菜", "淮扬菜", "徽菜", "晋菜", "鲁菜",
    "闽菜", "上海菜", "苏菜", "西北菜", "粤菜", "云南菜", "浙菜",
}

# 允许出现的“单字/简称” → 标准菜系
_CUISINE_ALIAS_MAP = {
    "川": "川菜",
    "粤": "粤菜",
    "鲁": "鲁菜",
    "闽": "闽菜",
    "苏": "苏菜",
    "浙": "浙菜",
    "徽": "徽菜",
    "湘": "湘菜",   # 你白名单里没有湘菜，但有些数据会出现；这里先不强行加到白名单
    "京": "北京菜",
    "沪": "上海菜",
    "滇": "云南菜",
    "黔": "贵州菜",
    "晋": "晋菜",
    "鄂": "鄂菜",
    "东北": "东北菜",
    "西北": "西北菜",
}

# 功效标准化（按你给的集合做归一）
_EFFICACY_NORM = {
    "驱寒": "驱寒暖身",
    "暖身": "驱寒暖身",
    "养胃": "健脾养胃",
    "健脾": "健脾养胃",
    "减脂": "减肥瘦身",
    "减肥": "减肥瘦身",
    "瘦身": "减肥瘦身",
    "清热": "清热去火",
    "去火": "清热去火",
    "止咳": "清肺止咳",
    "清肺": "清肺止咳",
}

# craft 常见归一（你的 craft 集合里是 “烧”，不是“红烧”）
_CRAFT_NORM = {
    "红烧": "烧",
}

# 去除否定 token 的尾巴垃圾
_NEG_TOKEN_TRIM_PATTERNS = [
    r"的菜有哪些$",
    r"的菜有吗$",
    r"的菜推荐.*$",
    r"的凉菜有哪些$",
    r"有哪些$",
    r"有吗$",
    r"推荐.*$",
    r"就行$",
]


# ====== helpers ======

def _extract_json(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def _coerce_list_fields(data: dict) -> None:
    """把 list 字段的 str/None 纠成 list，防止 pydantic 校验炸掉。"""
    for k in _LIST_FIELDS:
        v = data.get(k, None)
        if v is None:
            data[k] = []
        elif isinstance(v, str):
            v = v.strip()
            data[k] = [v] if v else []
        elif isinstance(v, (int, float)):
            data[k] = [str(v)]
        elif isinstance(v, list):
            pass
        else:
            data[k] = [str(v)]


def _normalize_lists(data: dict) -> None:
    # 去掉列表项里的奇怪空格，例如 " 肉丝" / "番 茄"
    for key in _LIST_FIELDS:
        if isinstance(data.get(key), list):
            data[key] = [re.sub(r"\s+", "", str(x)) for x in data[key] if str(x).strip()]

    # "酸甜口" -> "酸甜"
    if isinstance(data.get("taste"), list):
        data["taste"] = [x[:-1] if x.endswith("口") else x for x in data["taste"]]


def _has_explicit_time(q: str) -> bool:
    return bool(re.search(r"\d+\s*分钟|\d+\s*小时|半小时|三刻钟|一小时|一天|数小时|数天|廿分钟|十分钟", q))


def _guess_recipe_name(q: str) -> str | None:
    s = q.strip().strip("？?。.!！")
    patterns = [
        r"^(.+?)怎么做",
        r"^(.+?)的(?:口味|味道|耗时|用时|难度|工艺|步骤|材料|主料|辅料|调料|菜系|功效)是什么",
        r"^(.+?)需要哪些(?:主料|辅料|材料|调料)",
        r"^(.+?)需要什么(?:食材|材料|主料|辅料|调料)",
        r"^给我(.+?)的(?:主料|辅料|材料|调料)",
        r"^把(.+?)的(?:步骤|做法)",
        r"^(.+?)第\d+步",
        r"^(.+?)属于什么工艺",
        r"^(.+?)是什么工艺",
        r"^(.+?)要做多久",
        r"^(.+?)难度是",
        r"^(.+?)是什么菜系",
        r"^(.+?)的菜系是什么",
        r"^(.+?)有什么功效",
        r"^(.+?)的功效是什么",
        r"^帮我找[“\"『']?(.+?)[”\"』']?的做法",
    ]
    for p in patterns:
        m = re.search(p, s)
        if m:
            name = m.group(1).strip('“”"\' 『』 ')
            if name:
                return name
    return None


def _clean_recipe_name_tail(recipe_name: str) -> str:
    rn = recipe_name.strip().strip('“”"\' 『』 ')
    rn = re.sub(r"(第\d+步)$", "", rn)
    rn = re.sub(r"(步骤\d+)$", "", rn)
    rn = re.sub(r"(的用时|的耗时|的口味|的味道|的难度|的工艺|的菜系|的功效)$", "", rn)
    rn = rn.strip()
    return rn


def _looks_like_pantry_have(q: str) -> bool:
    return bool(re.search(r"(我有|我只有|只有|就剩下|还剩|剩下|有)\s*.+?(能做什么|做什么|推荐|还能做啥|还能做什么)", q))


def _extract_have_ingredients_from_text(q: str) -> list[str]:
    """
    从“我有/只有/有X但...”里补抽 include_ingredients
    """
    m = re.search(r"(我有|我只有|只有|就剩下|还剩|剩下|有)\s*([^。！？?]+)", q)
    if not m:
        return []
    seg = m.group(2)

    # 截断到 “能/还能/推荐/做点/做什么/但/但是/并且” 之前
    seg = re.split(r"(能做什么|做什么|推荐|还能|做点|但|但是|并且|并)", seg)[0]

    # 常见连接符分割
    parts = re.split(r"[，,、和及\s]+", seg)
    out = []
    for p in parts:
        p = p.strip('“”"\'『』()（） ')
        p = re.sub(r"\s+", "", p)
        if not p:
            continue
        # 过滤明显不是食材的词
        if p in ("推荐", "几个", "一些", "家常", "清淡"):
            continue
        out.append(p)
    return out


def _normalize_difficulty_list(diffs: list[str]) -> list[str]:
    out = []
    for d in diffs:
        if not d:
            continue
        d = d.strip()
        # 同义词归一
        if d in ("容易", "好做", "简单点", "容易点"):
            d = "简单"
        if d in ("中等", "一般"):
            d = "普通"
        if d in ("困难", "很难"):
            d = "高级"

        if d in _ALLOWED_DIFFICULTY and d not in out:
            out.append(d)
    return out


def _normalize_cuisine_list(cuisines: list[str]) -> list[str]:
    out = []
    for c in cuisines:
        if not c:
            continue
        c = c.strip()
        c = re.sub(r"\s+", "", c)

        # 单字/简称 → 标准
        if c in _CUISINE_ALIAS_MAP:
            c = _CUISINE_ALIAS_MAP[c]

        # 有些模型会输出 “川”/“粤” 或 “川式”
        if c.endswith("式") and c[:-1] in _CUISINE_ALIAS_MAP:
            c = _CUISINE_ALIAS_MAP[c[:-1]]

        # 最终只保留白名单内（避免 “红烧肉” 这种乱入）
        if c in _ALLOWED_CUISINE and c not in out:
            out.append(c)
    return out


def _normalize_craft_list(crafts: list[str]) -> list[str]:
    out = []
    for c in crafts:
        if not c:
            continue
        c = c.strip()
        c = re.sub(r"\s+", "", c)
        c = _CRAFT_NORM.get(c, c)
        # 去掉“凉菜/热菜/早餐”等类型词
        if c in ("凉菜", "热菜", "早餐"):
            continue
        out.append(c)
    # 去重保持顺序
    dedup = []
    for x in out:
        if x not in dedup:
            dedup.append(x)
    return dedup


def _normalize_efficacy_list(effs: list[str]) -> list[str]:
    out = []
    for e in effs:
        if not e:
            continue
        e = e.strip()
        e = re.sub(r"\s+", "", e)
        e = _EFFICACY_NORM.get(e, e)
        if e not in out:
            out.append(e)
    return out


def _trim_neg_token(token: str) -> str:
    t = token.strip('“”"\'『』()（） ')
    t = re.sub(r"\s+", "", t)
    for pat in _NEG_TOKEN_TRIM_PATTERNS:
        t = re.sub(pat, "", t)
    return t


def _apply_neg_rules_from_text(q: str, data: dict) -> None:
    """
    把“不要X/不放X/忌口X”这种纠到 exclude；
    把“不吃辣/不要甜”纠到 taste_neg；
    并避免把整段句子塞进 exclude。
    """
    # 1) “不辣”专门处理
    if "不辣" in q:
        if "辣" not in data.get("taste_neg", []):
            data["taste_neg"].append("辣")
        data["taste"] = [t for t in data.get("taste", []) if t != "不辣"]

    # 2) 否定模式抓取：把触发词后的片段切干净
    matches = re.findall(r"(不吃|不要|不放|忌口|过敏|不能吃|别放|去掉|不加)\s*([^，。！？、]+)", q)
    for _, raw_tok in matches:
        tok = _trim_neg_token(raw_tok)
        if not tok:
            continue

        # “葱蒜”这种合并词拆开
        if tok == "葱蒜":
            toks = ["葱", "蒜"]
        else:
            toks = re.split(r"[、和及,，\s]+", tok)
            toks = [t for t in toks if t]

        for t in toks:
            t = _trim_neg_token(t)
            if not t:
                continue

            # 口味否定：辣/甜/酸/苦/麻
            if any(k in t for k in _TASTE_NEG_KEYWORDS) or t in _TASTE_NEG_KEYWORDS:
                # “糖” -> taste_neg 甜，并且也可加入 exclude_ingredients（因为你图里糖是 Ingredient）
                if "糖" in t:
                    if "甜" not in data.get("taste_neg", []):
                        data["taste_neg"].append("甜")
                    if "糖" not in data.get("exclude_ingredients", []):
                        data["exclude_ingredients"].append("糖")
                else:
                    for k in _TASTE_NEG_KEYWORDS:
                        if k in t and k not in data.get("taste_neg", []):
                            data["taste_neg"].append(k)
            else:
                if t not in data.get("exclude_ingredients", []):
                    data["exclude_ingredients"].append(t)

    # 3) 如果 LLM 把“不要xxx”误放进 include_ingredients，挪到 exclude
    if any(t in q for t in _NEG_TRIGGERS):
        inc = data.get("include_ingredients", [])
        if inc:
            moved = []
            for x in inc:
                if x and isinstance(x, str) and x in q:
                    moved.append(x)
            if moved:
                data["include_ingredients"] = [x for x in inc if x not in moved]
                for x in moved:
                    if x not in data["exclude_ingredients"]:
                        data["exclude_ingredients"].append(x)


class Step1Parser:
    def __init__(self, llm) -> None:
        self.llm = llm

    def parse(self, q: str, prompt: str) -> Step1Parse:
        raw = self.llm.chat(prompt)
        data = _extract_json(raw)

        if not isinstance(data, dict):
            raise ValueError(f"LLM输出不是JSON对象：\n{raw}")

        # ===== 1) list 字段强制类型 =====
        _coerce_list_fields(data)

        # ===== 2) time 逻辑纠错 =====
        if data.get("time_minutes") in (None, "null"):
            data["time_minutes"] = None
            data["time_op"] = None
        if data.get("time_minutes") is None:
            data["time_op"] = None

        # ===== 3) limit 上限 =====
        if isinstance(data.get("limit"), int) and data["limit"] > 10:
            data["limit"] = 10
        if not isinstance(data.get("limit"), int) or data["limit"] <= 0:
            data["limit"] = 10

        # ===== 4) 轻度标准化 =====
        _normalize_lists(data)

        # ===== 5) recipe_name 回填 & 尾巴清洗 =====
        if not data.get("recipe_name"):
            guess = _guess_recipe_name(q)
            if guess:
                data["recipe_name"] = guess
        if isinstance(data.get("recipe_name"), str) and data["recipe_name"]:
            data["recipe_name"] = _clean_recipe_name_tail(data["recipe_name"])

        # ===== 6) 否定/忌口 =====
        _apply_neg_rules_from_text(q, data)

        # ===== 7) “我有/只有/有…”补抽 include =====
        if _looks_like_pantry_have(q):
            have = _extract_have_ingredients_from_text(q)
            for x in have:
                if x and x not in data["include_ingredients"] and x not in data["exclude_ingredients"]:
                    data["include_ingredients"].append(x)

        # ===== 8) intent 纠错 =====
        # 8.1 排除食材属于筛选，不是 BY_INGREDIENTS
        if (data.get("exclude_ingredients") or []) and data.get("intent") == "RECIPE_BY_INGREDIENTS":
            data["intent"] = "RECIPE_SEARCH"

        # ===== 9) ask_field 回填（属性问法） =====
        if data.get("intent") == "RECIPE_ATTRIBUTE":
            if ("多久" in q or "用时" in q or "耗时" in q) and (data.get("ask_field") in (None, "")):
                data["ask_field"] = "duration"
            if ("菜系" in q) and (data.get("ask_field") in (None, "")):
                data["ask_field"] = "cuisine"
            if ("功效" in q) and (data.get("ask_field") in (None, "")):
                data["ask_field"] = "efficacy"

        # ask_field 非空则必须有 recipe_name
        if data.get("ask_field") is not None and not data.get("recipe_name"):
            guess = _guess_recipe_name(q)
            if guess:
                data["recipe_name"] = guess

        # ===== 10) RECIPE_ATTRIBUTE 查询字段时：对应列表必须清空（避免 LLM 乱填） =====
        if data.get("intent") == "RECIPE_ATTRIBUTE" and data.get("ask_field") == "cuisine":
            data["cuisine"] = []
        if data.get("intent") == "RECIPE_ATTRIBUTE" and data.get("ask_field") == "efficacy":
            data["efficacy"] = []

        # ===== 11) RECIPE_EFFICACY：强制 efficacy=[]（只查，不筛） =====
        if data.get("intent") == "RECIPE_EFFICACY":
            data["efficacy"] = []

        # ===== 12) 纠正 “红烧肉需要什么食材” 被塞进 include 的情况 =====
        if data.get("intent") in ("RECIPE_INGREDIENTS", "RECIPE_DETAIL", "RECIPE_STEPS", "RECIPE_ATTRIBUTE", "RECIPE_EFFICACY"):
            if not data.get("recipe_name"):
                inc = data.get("include_ingredients", [])
                if len(inc) == 1 and not _looks_like_pantry_have(q):
                    data["recipe_name"] = inc[0]
                    data["include_ingredients"] = []
                    data["recipe_name"] = _clean_recipe_name_tail(data["recipe_name"])

        # ===== 13) craft / difficulty / cuisine / efficacy 归一 + 白名单过滤 =====
        data["craft"] = _normalize_craft_list(data.get("craft", []))
        data["difficulty"] = _normalize_difficulty_list(data.get("difficulty", []))
        data["cuisine"] = _normalize_cuisine_list(data.get("cuisine", []))
        data["efficacy"] = _normalize_efficacy_list(data.get("efficacy", []))

        # ===== 14) 明确时间回填（只在句子里真的出现时间） =====
        if data.get("time_minutes") is None and _has_explicit_time(q):
            m = re.search(r"(\d+)\s*分钟", q)
            if m:
                data["time_minutes"] = int(m.group(1))
        if data.get("time_minutes") is None and _has_explicit_time(q):
            zh_map = {
                "十分钟": 10,
                "廿分钟": 20,
                "半小时": 30,
                "三刻钟": 45,
                "一小时": 60,
                "数小时": 180,
                "一天": 1440,
                "数天": 2880,
            }
            for k, v in zh_map.items():
                if k in q:
                    data["time_minutes"] = v
                    break

        # time_op：如果句子暗示“以内/能做完/能炖好/能做的”
        if isinstance(data.get("time_minutes"), int) and data.get("time_op") is None:
            if re.search(r"(以内|不超过|最多|至多|能做完|能做的|能炖好|能完成|能做)", q):
                data["time_op"] = "<="

        # ===== validate =====
        try:
            return Step1Parse.model_validate(data)
        except ValidationError as e:
            raise ValueError(
                f"Step1 校验失败：{e}\n\nLLM原始输出：\n{raw}\n\n纠正后数据：\n{data}"
            ) from e
