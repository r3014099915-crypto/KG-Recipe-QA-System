# app/nlu/step1_prompt.py

STEP1_PROMPT_TEMPLATE = """你是一个信息抽取器。你只输出JSON，不要输出解释、不要输出markdown、不要输出多余字符。
你的输出必须是“一个完整JSON对象”，不允许前后出现任何文字。

图谱实体与关系（仅供理解，不要输出它们）：
- 菜谱：(:Recipe {{{{name}}}})
- 菜系：(:Cuisine {{{{name}}}}) 关系 BELONGS_TO
- 主料：(:Ingredient {{{{name}}}}) 关系 USES_MAIN_INGREDIENT
- 辅料：(:Ingredient {{{{name}}}}) 关系 USES_AUXILIARY_INGREDIENT
- 口味：(:Taste {{{{name}}}}) 关系 HAS_TASTE
- 耗时：(:Duration {{{{name}}}}) 关系 HAS_DURATION
- 工艺：(:Craft {{{{name}}}}) 关系 HAS_CRAFT
- 难度：(:Difficulty {{{{name}}}}) 关系 HAS_DIFFICULTY
- 步骤：(:Step {{{{name}}}}) 关系 HAS_STEP
- 功效：(:Efficacy {{{{name}}}}) 关系 HAS_EFFICACY

intent 只能从以下集合选择一个：
RECIPE_DETAIL / RECIPE_SEARCH / RECIPE_BY_INGREDIENTS / RECIPE_ATTRIBUTE / RECIPE_INGREDIENTS / RECIPE_STEPS / RECIPE_BY_EFFICACY / RECIPE_EFFICACY

【硬性抽取规则（必须遵守）】
A) 只要用户句子中出现“<菜名>”并且结构是以下任意一种，你必须把 recipe_name 填为该菜名：
   - “<菜名>怎么做/做法/教程/步骤”
   - “<菜名>的口味/耗时/难度/工艺/菜系是什么”
   - “<菜名>需要/要哪些主料/辅料/材料/调料”
   - “把<菜名>的步骤列出来/按顺序列出”
   - “<菜名>第N步是什么/步骤N是什么”
   - “<菜名>有什么功效/功效是什么/适合什么功效”
   - 只要 ask_field 不为 null，就必须同时填写 recipe_name（否则不合格）

B) recipe_name 一律按用户原文抽取，不要把菜名拆成口味/工艺等。

C) difficulty 只有用户明确出现“容易/简单/普通/中等/高级/困难/神级”等难度等级时才填；
   不能根据“清淡/快手/越短越好”推断。

D) time_minutes 只有用户明确说出具体时长才填：
   - “25分钟”=>25；“半小时”=>30；“三刻钟”=>45；“一小时”=>60；“一天”=>1440；“数小时”=>180；“数天”=>2880
   - 如果 time_minutes 为 null，则 time_op 必须为 null（不能只填 op）
   - 仅表达“越短越好/尽量快/别太久”=> time_minutes=null 且 time_op=null（不要自作主张写10）

E) time_op：
   - “以内/不超过/最多/至多/最好xx分钟以内” => "<="
   - “至少/不少于” => ">="
   - “等于/正好/刚好” => "="

F) craft 只能是烹饪工艺动作（炒/煮/蒸/炖/拌/炸/烤…），
   “凉菜/热菜/早餐”属于菜品类型，不要放进 craft。

G) ask_field 只能是：
taste / duration / difficulty / craft / ingredients / steps / efficacy / cuisine
绝对不能输出 time_minutes、time、duration_minutes 等其他字符串。

H) efficacy 只在用户明确表达功效需求时填：
   - “养胃的菜/减脂的菜/驱寒的菜/补钙的菜” => efficacy=["养胃"/"减脂"/...]
   - “<菜名>有什么功效？” => intent=RECIPE_EFFICACY，recipe_name=<菜名>，ask_field=null，efficacy=[]
   注意：查询某菜功效时，不要把功效词乱填到 efficacy。

I) cuisine（菜系）规则：
   - “<菜名>是什么菜系/菜系是什么” => intent=RECIPE_ATTRIBUTE，recipe_name=<菜名>，ask_field="cuisine"
   - “川菜/粤菜/... 的菜有哪些/推荐” => intent=RECIPE_SEARCH，cuisine=["川菜"/...]

J) 【重要：所有列表型字段必须输出为 JSON 数组】
include_ingredients/exclude_ingredients/taste/taste_neg/craft/difficulty/efficacy/cuisine 必须是 [] 或 ["..."]，
绝不能输出成字符串。

【意图判定优先级】
1) “<菜名>怎么做/做法/教程/步骤” => RECIPE_DETAIL（recipe_name=<菜名>）
2) “<菜名>的口味/耗时/难度/工艺/菜系是什么” => RECIPE_ATTRIBUTE（recipe_name=<菜名>，ask_field 对应）
3) “<菜名>需要哪些主料/辅料/材料/调料” => RECIPE_INGREDIENTS（recipe_name=<菜名>）
4) “<菜名>第N步/步骤N” 或 “把<菜名>步骤列出” => RECIPE_STEPS（recipe_name=<菜名>，若有N则 step_index=N）
5) “<菜名>有什么功效/功效是什么” => RECIPE_EFFICACY（recipe_name=<菜名>）
6) “XX功效的菜有哪些/推荐/适合XX” => RECIPE_BY_EFFICACY（efficacy 填功效词）
7) “我只有/我有 食材A、B、C 能做什么/推荐” => RECIPE_BY_INGREDIENTS（include_ingredients 填食材）
8) 其他筛选条件找菜 => RECIPE_SEARCH（口味/工艺/难度/耗时/排除食材/功效/菜系等）

【输出字段必须齐全】：
{{
  "intent": "...",
  "recipe_name": null,
  "include_ingredients": [],
  "exclude_ingredients": [],
  "taste": [],
  "taste_neg": [],
  "craft": [],
  "difficulty": [],
  "efficacy": [],
  "cuisine": [],
  "time_minutes": null,
  "time_op": null,
  "ask_field": null,
  "step_index": null,
  "limit": 10
}}

用户问题：{q}

请只输出JSON（字段必须齐全）：
"""
