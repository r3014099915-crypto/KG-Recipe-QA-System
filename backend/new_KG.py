import json
import os
import glob
from neo4j import GraphDatabase
import base64
from collections import defaultdict
from tqdm import tqdm  # 进度条支持，可选

class MeishichinaKnowledgeGraph:
    def __init__(self, uri, user, password, batch_size=100):
        """
        初始化知识图谱构建器
        
        Args:
            uri: Neo4j数据库URI
            user: 用户名
            password: 密码
            batch_size: 批量处理大小，优化性能
        """
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.image_map = {} 
        self.batch_size = batch_size
        
        # 【完善版】菜系拼音到中文的映射表
        self.cuisine_map = {
            # --- 八大菜系 & 知名菜系 ---
            'chuancai': '川菜',
            'lucai': '鲁菜',
            'yuecai': '粤菜',
            'sucai': '苏菜',
            'zhecai': '浙菜',
            'mincai': '闽菜',
            'xiangcai': '湘菜',
            'huicai': '徽菜',
            
            # --- 地方特色菜系 ---
            'huaiyangcai': '淮扬菜',
            'yucai': '豫菜',       # 河南
            'jincai': '晋菜',      # 山西
            'ecai': '鄂菜',        # 湖北
            
            # --- 地域名菜 (兼容 "地名" 和 "地名+菜" 两种拼音格式) ---
            'beijingcai': '北京菜',
            'shanghaicai': '上海菜',
            'dongbeicai': '东北菜',
            'xibeicai': '西北菜',
            'yunnancai': '云南菜',
            'guizhoucai': '贵州菜',
            'jiangxicai': '江西菜',
            'hubeicai': '湖北菜',
            'hunaicai': '湖南菜',
            'shandongcai': '山东菜',
            'sichuancai': '四川菜',
            'guangdongcai': '广东菜',
            'jiangsucai': '江苏菜',
            'zhejiangcai': '浙江菜',
            'fujiancai': '福建菜',
            'anhuitcai': '安徽菜',
            
            # 备用映射，处理常见变体
            'beijing': '北京菜',
            'shanghai': '上海菜',
            'dongbei': '东北菜',
            'xibei': '西北菜',
        }
        
        # 功效标准化映射（可选，用于统一功效名称）
        self.efficacy_standardization = {
            '壮阳补肾': '补肾壮阳',
            '补肾壮阳': '补肾壮阳',
            '壮阳': '补肾壮阳',
            '补钙': '补钙',
            '补铁': '补铁',
            '补血': '补血',
            '下奶': '催乳',
            '催乳': '催乳',
            '通乳': '催乳',
            '健脾胃': '健脾养胃',
            '健脾开胃': '健脾养胃',
            '开胃': '健脾养胃',
            '提高免疫力': '增强免疫力',
            '增强免疫': '增强免疫力',
            '抗疲劳': '缓解疲劳',
            '缓解疲劳': '缓解疲劳',
            '清热解毒': '清热解毒',
            '清热': '清热解毒',
            '降火': '清热解毒',
            '美容养颜': '美容养颜',
            '美颜': '美容养颜',
            '养颜': '美容养颜',
            '减肥瘦身': '减肥瘦身',
            '减肥': '减肥瘦身',
            '瘦身': '减肥瘦身',
            '降血压': '降血压',
            '降压': '降血压',
            '降血脂': '降血脂',
            '降脂': '降血脂',
            '降血糖': '降血糖',
            '降糖': '降血糖',
        }

    def close(self):
        """关闭数据库连接"""
        self.driver.close()
        
    def clear_database(self):
        """清空数据库"""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("数据库已清空")
    
    def create_constraints(self):
        """创建索引和唯一约束"""
        with self.driver.session() as session:
            constraints = [
                # Recipe 核心约束
                "CREATE CONSTRAINT recipe_id IF NOT EXISTS FOR (r:Recipe) REQUIRE r.id IS UNIQUE",
                "CREATE INDEX recipe_norm_name IF NOT EXISTS FOR (r:Recipe) ON (r.normalized_name)",
                "CREATE INDEX recipe_display_name IF NOT EXISTS FOR (r:Recipe) ON (r.display_name)",
                
                # 基础节点约束
                "CREATE CONSTRAINT alias_name IF NOT EXISTS FOR (a:Alias) REQUIRE a.name IS UNIQUE",
                "CREATE CONSTRAINT ingredient_name IF NOT EXISTS FOR (i:Ingredient) REQUIRE i.name IS UNIQUE",
                "CREATE CONSTRAINT cuisine_name IF NOT EXISTS FOR (c:Cuisine) REQUIRE c.name IS UNIQUE",
                
                # 元数据节点约束
                "CREATE CONSTRAINT taste_name IF NOT EXISTS FOR (t:Taste) REQUIRE t.name IS UNIQUE",      
                "CREATE CONSTRAINT craft_name IF NOT EXISTS FOR (c:Craft) REQUIRE c.name IS UNIQUE",      
                "CREATE CONSTRAINT difficulty_name IF NOT EXISTS FOR (d:Difficulty) REQUIRE d.name IS UNIQUE", 
                "CREATE CONSTRAINT duration_name IF NOT EXISTS FOR (d:Duration) REQUIRE d.name IS UNIQUE", 
                
                # 【关键修改】功效(Efficacy)节点的唯一约束
                "CREATE CONSTRAINT efficacy_name IF NOT EXISTS FOR (e:Efficacy) REQUIRE e.name IS UNIQUE",
                
                # 步骤ID约束
                "CREATE CONSTRAINT step_id IF NOT EXISTS FOR (s:Step) REQUIRE s.id IS UNIQUE"
            ]
            
            # 统一执行所有约束
            for constraint in constraints:
                try:
                    session.run(constraint)
                except Exception as e:
                    print(f"约束/索引提示: {e}")
            print("约束与索引创建完成")

    def build_image_index(self, base_path):
        """建立图片索引"""
        print("正在建立图片索引...")
        search_pattern = os.path.join(base_path, "*_images", "*")
        for image_path in glob.glob(search_pattern):
            if os.path.isfile(image_path):
                filename = os.path.basename(image_path)
                self.image_map[filename] = image_path
        print(f"图片索引建立完成，共找到 {len(self.image_map)} 张图片")

    def get_image_base64(self, image_filename):
        """获取图片的base64编码"""
        if not image_filename or image_filename == 'None':
            return None, None
        full_path = self.image_map.get(image_filename)
        if full_path and os.path.exists(full_path):
            try:
                with open(full_path, 'rb') as img_file:
                    b64_str = base64.b64encode(img_file.read()).decode('utf-8')
                    return full_path, b64_str
            except Exception as e:
                pass
        return None, None

    def standardize_efficacy_name(self, efficacy_name):
        """标准化功效名称"""
        if not efficacy_name or not isinstance(efficacy_name, str):
            return ""
        
        # 去除空白字符
        efficacy_name = efficacy_name.strip()
        
        # 使用标准化映射
        standardized = self.efficacy_standardization.get(efficacy_name, efficacy_name)
        
        return standardized

    def normalize_cuisine_name(self, category):
        """标准化菜系名称，只保留第一个并转换为中文"""
        if not category or not isinstance(category, str):
            return None
        
        # 转换为小写以便匹配
        category_lower = category.lower()
        
        # 使用映射表获取中文名，如果不存在则返回原始值
        chinese_category = self.cuisine_map.get(category_lower, category_lower)
        
        # 确保返回的是字符串
        return str(chinese_category)

    def create_recipe_batch(self, tx, batch_items):
        """批量创建菜谱节点和关系"""
        for item in batch_items:
            try:
                self._create_single_recipe(tx, item)
            except Exception as e:
                print(f"导入单个菜谱出错 (ID: {item.get('id')}): {e}")

    def _create_single_recipe(self, tx, item):
        """创建单个菜谱的所有节点和关系"""
        # 1. 准备图片
        img_path, img_b64 = self.get_image_base64(item.get('image'))
        
        # 2. 创建核心 Recipe 节点
        query_recipe = """
        MERGE (r:Recipe {id: $id})
        SET r.display_name = $display_name,
            r.normalized_name = $normalized_name,
            r.effect = $effect, 
            r.image_path = $image_path,
            r.image_base64 = $image_base64,
            r.has_image = $has_image,
            r.graph_name = $graph_name,
            r.name = $display_name
        """
        graph_name = item['display_name']
        tx.run(query_recipe, 
               id=item['id'],
               display_name=item['display_name'],
               normalized_name=item['normalized_name'],
               effect=item.get('effect', ''),
               image_path=img_path,
               image_base64=img_b64,
               has_image=(img_b64 is not None),
                graph_name=graph_name)

        # 3. 【关键修改】关联菜系 - 只保留第一个菜系
        categories = item.get('categories', [])
        if categories:
            # 只取第一个菜系，并标准化
            primary_category = categories[0]
            chinese_category = self.normalize_cuisine_name(primary_category)
            
            if chinese_category:
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (c:Cuisine {name: $c}) 
                ON CREATE SET c.name = $c
                MERGE (r)-[:BELONGS_TO {is_primary: true}]->(c)
                """, 
                id=item['id'], c=chinese_category)
        # 4. 关联别名 (Aliases)
        for alias in item.get('aliases', []):
            if alias and isinstance(alias, str):
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (a:Alias {name: $a}) 
                MERGE (r)-[:HAS_ALIAS]->(a)
                """, 
                id=item['id'], a=alias.strip())

        # 5. 【关键修改】处理功效 - 每个功效创建独立节点
        efficacies = item.get('efficacy', [])
        if efficacies:
            for eff_name in efficacies:
                if eff_name and isinstance(eff_name, str):
                    # 标准化功效名称
                    standardized_eff = self.standardize_efficacy_name(eff_name)
                    
                    if standardized_eff:
                        tx.run("""
                        MATCH (r:Recipe {id: $id}) 
                        MERGE (e:Efficacy {name: $name})
                        SET e.standardized_name = $standardized_name
                        MERGE (r)-[:HAS_EFFICACY]->(e)
                        """, 
                        id=item['id'], 
                        name=standardized_eff,
                        standardized_name=standardized_eff)
        
        # 6. 处理原料 - 主料
        main_ingredients = item.get('ingredients', {}).get('main', [])
        for ing in main_ingredients:
            ing_name = ing.get('name')
            if ing_name and isinstance(ing_name, str):
                tx.run("""
                MATCH (r:Recipe {id: $id})
                MERGE (i:Ingredient {name: $name})
                SET i.is_common = $is_common,
                    i.category = 'main'
                MERGE (r)-[u:USES_MAIN_INGREDIENT]->(i)
                SET u.amount = $amount,
                    u.unit = COALESCE($unit, '')
                """, 
                id=item['id'], 
                name=ing_name.strip(),
                amount=ing.get('amount', ''),
                is_common=self.is_common_ingredient(ing_name),
                unit=self.extract_unit(ing.get('amount', '')))

        # 7. 处理辅料 (特殊处理元数据)
        auxiliary_ingredients = item.get('ingredients', {}).get('auxiliary', [])
        for ing in auxiliary_ingredients:
            name = ing.get('name')
            value = ing.get('amount', '') 
            
            if not name or not isinstance(name, str):
                continue

            # 处理特殊元数据
            if name == '口味':
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (t:Taste {name: $val}) 
                MERGE (r)-[:HAS_TASTE]->(t)
                """,
                id=item['id'], val=value)
            
            elif name == '工艺':
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (c:Craft {name: $val}) 
                MERGE (r)-[:HAS_CRAFT]->(c)
                """,
                id=item['id'], val=value)
            
            elif name == '难度':
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (d:Difficulty {name: $val}) 
                MERGE (r)-[:HAS_DIFFICULTY]->(d)
                """,
                id=item['id'], val=value)
            
            elif name == '耗时':
                tx.run("""
                MATCH (r:Recipe {id: $id}) 
                MERGE (d:Duration {name: $val}) 
                MERGE (r)-[:HAS_DURATION]->(d)
                """,
                id=item['id'], val=value)
            
            else:
                # 普通辅料
                ing_type = ing.get('type', 'auxiliary')
                tx.run("""
                MATCH (r:Recipe {id: $id})
                MERGE (i:Ingredient {name: $name})
                SET i.is_common = $is_common,
                    i.category = 'auxiliary'
                MERGE (r)-[u:USES_AUXILIARY_INGREDIENT]->(i)
                SET u.amount = $amount,
                    u.original_type = $ing_type,
                    u.unit = COALESCE($unit, '')
                """, 
                id=item['id'], 
                name=name.strip(),
                amount=value,
                ing_type=ing_type,
                is_common=self.is_common_ingredient(name),
                unit=self.extract_unit(value))

        # 8. 处理步骤
        steps = item.get('steps', [])
        for idx, step_content in enumerate(steps):
            if step_content and isinstance(step_content, str):
                step_id = f"{item['id']}_step_{idx+1}"
                tx.run("""
                MATCH (r:Recipe {id: $id})
                MERGE (s:Step {id: $step_id})
                SET s.order = $order, 
                    s.content = $content,
                    s.step_number = $order
                MERGE (r)-[:HAS_STEP {step_order: $order}]->(s)
                """, 
                id=item['id'], 
                step_id=step_id, 
                order=idx+1, 
                content=step_content.strip())

    def extract_unit(self, amount_str):
        """从数量字符串中提取单位"""
        if not isinstance(amount_str, str):
            return ''
        
        # 常见的中文单位
        units = ['克', 'g', '千克', 'kg', '毫升', 'ml', '升', 'l', 
                '个', '片', '块', '条', '根', '瓣', '勺', '汤匙', 
                '茶匙', '杯', '碗', '适量', '少许', '适量', '适量']
        
        for unit in units:
            if unit in amount_str:
                return unit
        
        return ''

    def is_common_ingredient(self, ingredient_name):
        """判断是否为常见食材"""
        if not ingredient_name:
            return False
        
        common_ingredients = {
            '盐', '糖', '油', '酱油', '醋', '料酒', '姜', '蒜', '葱', 
            '辣椒', '花椒', '味精', '鸡精', '生抽', '老抽', '淀粉',
            '胡椒粉', '芝麻', '蚝油', '水', '白糖', '食盐', '姜片', 
            '大葱', '蒜片', '蒜末', '姜末', '葱花', '香菜', '香油',
            '植物油', '食用油', '花生油', '橄榄油', '麻油'
        }
        
        return ingredient_name in common_ingredients

    def analyze_data(self, data):
        """分析数据统计信息"""
        print("正在分析数据...")
        
        stats = {
            'total_recipes': len(data),
            'recipes_with_efficacy': 0,
            'recipes_with_categories': 0,
            'efficacy_counts': defaultdict(int),
            'cuisine_counts': defaultdict(int),
            'avg_efficacy_per_recipe': 0,
            'max_efficacies': 0,
            'multi_cuisine_recipes': 0
        }
        
        total_efficacies = 0
        multi_cuisine_count = 0
        
        for item in data:
            # 统计功效
            efficacies = item.get('efficacy', [])
            if efficacies:
                stats['recipes_with_efficacy'] += 1
                total_efficacies += len(efficacies)
                stats['max_efficacies'] = max(stats['max_efficacies'], len(efficacies))
                
                for eff in efficacies:
                    if eff:
                        standardized = self.standardize_efficacy_name(eff)
                        stats['efficacy_counts'][standardized] += 1
            
            # 统计菜系
            categories = item.get('categories', [])
            if categories:
                stats['recipes_with_categories'] += 1
                
                # 统计多菜系菜品
                if len(categories) > 1:
                    multi_cuisine_count += 1
                
                # 只统计第一个菜系
                if categories:
                    primary_category = categories[0]
                    chinese_category = self.normalize_cuisine_name(primary_category)
                    stats['cuisine_counts'][chinese_category] += 1
        
        # 计算平均值
        if stats['recipes_with_efficacy'] > 0:
            stats['avg_efficacy_per_recipe'] = total_efficacies / stats['recipes_with_efficacy']
        
        stats['multi_cuisine_recipes'] = multi_cuisine_count
        
        return stats

    def import_processed_data(self, json_path):
        """导入处理后的JSON数据到Neo4j"""
        if not os.path.exists(json_path):
            print(f"错误: 找不到文件 {json_path}")
            return
        
        print(f"正在读取数据: {json_path}")
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
            return
        except Exception as e:
            print(f"文件读取错误: {e}")
            return
        
        print(f"成功读取 {len(data)} 个菜谱")
        
        # 分析数据统计
        stats = self.analyze_data(data)
        
        print("\n" + "="*60)
        print("数据统计信息:")
        print("="*60)
        print(f"总菜谱数: {stats['total_recipes']}")
        print(f"包含功效的菜谱: {stats['recipes_with_efficacy']} ({stats['recipes_with_efficacy']/stats['total_recipes']*100:.1f}%)")
        print(f"包含菜系的菜谱: {stats['recipes_with_categories']} ({stats['recipes_with_categories']/stats['total_recipes']*100:.1f}%)")
        print(f"多菜系菜品: {stats['multi_cuisine_recipes']} 个")
        print(f"平均每个菜的功效数: {stats['avg_efficacy_per_recipe']:.2f}")
        print(f"最大功效数: {stats['max_efficacies']}")
        
        # 显示最常见的功效
        print(f"\n最常见的功效（前10）:")
        sorted_efficacies = sorted(stats['efficacy_counts'].items(), key=lambda x: x[1], reverse=True)[:10]
        for eff, count in sorted_efficacies:
            print(f"  {eff}: {count} 次")
        
        # 显示最常见的菜系
        print(f"\n最常见的菜系（前10）:")
        sorted_cuisines = sorted(stats['cuisine_counts'].items(), key=lambda x: x[1], reverse=True)[:10]
        for cuisine, count in sorted_cuisines:
            print(f"  {cuisine}: {count} 次")
        
        print("\n" + "="*60)
        print("开始导入数据到Neo4j...")
        print("="*60)
        
        # 使用进度条（如果安装了tqdm）
        try:
            from tqdm import tqdm
            data_iter = tqdm(data, desc="导入进度")
        except ImportError:
            data_iter = data
            print(f"准备导入 {len(data)} 个菜谱实体...")
        
        # 批量导入
        with self.driver.session() as session:
            # 分批处理以提高性能
            for i in range(0, len(data), self.batch_size):
                batch = data[i:i + self.batch_size]
                
                try:
                    session.execute_write(self.create_recipe_batch, batch)
                except Exception as e:
                    print(f"批量导入出错 (批次 {i//self.batch_size + 1}): {e}")
                    # 可选：逐个处理失败的批次
                    for item in batch:
                        try:
                            session.execute_write(self._create_single_recipe, item)
                        except Exception as single_e:
                            print(f"  单个菜谱失败 (ID: {item.get('id')}): {single_e}")
                
                # 显示进度（如果不使用tqdm）
                if 'tqdm' not in locals():
                    if (i + self.batch_size) % (self.batch_size * 5) == 0 or i + self.batch_size >= len(data):
                        print(f"进度: {min(i + self.batch_size, len(data))}/{len(data)}")
        
        print("=== 数据导入完成 ===")
        

        # 验证导入结果
        self.verify_import()

    def verify_import(self):
        """验证导入结果"""
        print("\n正在验证导入结果...")
        
        with self.driver.session() as session:
            # 查询节点数量
            queries = [
                ("菜谱节点", "MATCH (r:Recipe) RETURN count(r) as count"),
                ("食材节点", "MATCH (i:Ingredient) RETURN count(i) as count"),
                ("菜系节点", "MATCH (c:Cuisine) RETURN count(c) as count"),
                ("功效节点", "MATCH (e:Efficacy) RETURN count(e) as count"),
                ("别名节点", "MATCH (a:Alias) RETURN count(a) as count"),
                ("步骤节点", "MATCH (s:Step) RETURN count(s) as count"),
            ]
            
            for label, query in queries:
                result = session.run(query).single()
                if result:
                    print(f"  {label}: {result['count']}")
            
            # 查询关系数量
            print("\n关系统计:")
            rel_query = """
            MATCH ()-[r]->()
            RETURN type(r) as rel_type, count(r) as count
            ORDER BY count DESC
            """
            
            result = session.run(rel_query)
            for record in result:
                print(f"  {record['rel_type']}: {record['count']}")
            
            # 查询有最多功效的菜谱
            print("\n有最多功效的菜谱（前5）:")
            top_efficacies_query = """
            MATCH (r:Recipe)-[:HAS_EFFICACY]->(e:Efficacy)
            WITH r, count(e) as eff_count
            ORDER BY eff_count DESC
            LIMIT 5
            RETURN r.id as recipe_id, r.display_name as name, eff_count
            """
            
            result = session.run(top_efficacies_query)
            for record in result:
                print(f"  {record['recipe_id']} ({record['name']}): {record['eff_count']} 个功效")

def main():
    """主函数"""
    # 配置信息
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "your_password"   # 替换为你的密码
    DATA_ROOT = "data" 
    PROCESSED_JSON_FILE = os.path.join(DATA_ROOT, "processed_recipes_graph_ready.json")
    
    # 创建知识图谱实例
    kg = MeishichinaKnowledgeGraph(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, batch_size=100)
    
    try:
        # 清空数据库（可选，小心使用）
        print("警告：这将清空数据库中的所有数据！")
        confirm = input("是否继续？(yes/no): ")
        if confirm.lower() != 'yes':
            print("已取消操作")
            return
        
        kg.clear_database()
        kg.create_constraints()
        kg.build_image_index(DATA_ROOT)
        kg.import_processed_data(PROCESSED_JSON_FILE)
        
        print("\n" + "="*60)
        print("知识图谱构建完成！")
        print("="*60)
        
    except Exception as e:
        print(f"构建过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        kg.close()

if __name__ == "__main__":
    main()