import requests
from bs4 import BeautifulSoup
import json
import os
import time
import random
from urllib.parse import urljoin
from collections import defaultdict
import re

class MeishichinaSpider:
    def __init__(self):
        self.base_url = "https://home.meishichina.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
            'Referer': 'https://home.meishichina.com/'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # 创建保存目录
        self.image_dir = "data/东北菜_images"
        self.json_dir = "data/东北菜_json"
        os.makedirs(self.image_dir, exist_ok=True)
        os.makedirs(self.json_dir, exist_ok=True)
        
        # 用于处理重名菜品
        self.name_counter = defaultdict(int)
        self.processed_urls = set()  # 去重用
        
    def get_page(self, url, retry=3):
        """获取页面内容"""
        for i in range(retry):
            try:
                response = self.session.get(url, timeout=30)
                response.encoding = 'utf-8'
                if response.status_code == 200:
                    return response.text
                else:
                    print(f"请求失败，状态码: {response.status_code}")
                    # 如果是404，可能是URL格式不对，尝试测试其他格式
                    if response.status_code == 404:
                        print(f"URL可能已失效: {url}")
                        return None
            except Exception as e:
                print(f"请求出错 (尝试 {i+1}/{retry}): {e}")
                time.sleep(2)
        return None
    
    def download_image(self, img_url, dish_name):
        """下载图片并按菜品名称命名"""
        try:
            # 处理重名菜品
            self.name_counter[dish_name] += 1
            count = self.name_counter[dish_name]
            
            # 清理文件名中的非法字符
            safe_name = re.sub(r'[<>:"/\\|?*]', '', dish_name)
            
            # 如果是第一次出现，不加后缀；否则加上序号
            if count == 1:
                filename = f"{safe_name}.jpg"
            else:
                filename = f"{safe_name}_{count}.jpg"
            
            filepath = os.path.join(self.image_dir, filename)
            
            # 如果文件已存在，跳过下载
            if os.path.exists(filepath):
                print(f"  ✓ 图片已存在: {filename}")
                return filename
            
            # 添加Referer头部，避免图片403
            headers = self.headers.copy()
            headers['Referer'] = 'https://home.meishichina.com/'
            
            response = requests.get(img_url, headers=headers, timeout=30)
            if response.status_code == 200:
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                print(f"  ✓ 图片下载成功: {filename}")
                return filename
            else:
                print(f"  ✗ 图片下载失败，状态码: {response.status_code}")
                return None
        except Exception as e:
            print(f"  ✗ 下载图片出错: {e}")
            return None
    
    def clean_text(self, text):
        """清理文本"""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', text)
        text = text.replace('\u3000', ' ')  # 替换全角空格
        return text.strip()
    
    def parse_list_page(self, html):
        """解析列表页"""
        soup = BeautifulSoup(html, 'html.parser')
        dishes = []

        # 尝试多种选择器
        # 选择器1：最新推荐页面的选择器
        items = soup.select('ul.on li')
        
        # 选择器2：如果没有找到，尝试菜系页面的选择器
        if not items:
            items = soup.select('li[data-id]')
        
        # 选择器3：尝试其他常见的选择器
        if not items:
            items = soup.select('div.recipe-list li, ul.recipe_list li, .list li')
        
        # 选择器4：如果还是没找到，尝试找所有包含菜谱链接的容器
        if not items:
            # 先找到所有包含/recipe-的链接，然后找到它们的父容器
            recipe_links = soup.select('a[href*="/recipe-"]')
            if recipe_links:
                # 收集所有包含菜谱链接的父元素
                parent_elements = set()
                for link in recipe_links:
                    # 向上查找合适的父容器
                    parent = link.parent
                    while parent and parent.name != 'body':
                        if parent.name in ['li', 'div']:
                            parent_elements.add(parent)
                            break
                        parent = parent.parent
                
                items = list(parent_elements)
        
        print(f"找到 {len(items)} 个菜谱项")
        
        for item in items:
            try:
                # 查找所有链接
                link_tags = item.select('a')
                if not link_tags:
                    continue

                detail_url = None
                dish_name = None

                for link_tag in link_tags:
                    href = link_tag.get('href', '')
                    # 查找菜谱链接
                    if '/recipe-' in href:
                        detail_url = href
                        
                        # 尝试从多个位置获取菜名
                        # 1. 从链接的p标签获取
                        name_tag = link_tag.select_one('p')
                        if name_tag:
                            dish_name = self.clean_text(name_tag.get_text())
                        
                        # 2. 如果p标签没有，从链接的title属性获取
                        if not dish_name:
                            title = link_tag.get('title', '')
                            if title:
                                dish_name = self.clean_text(title)
                        
                        # 3. 从图片的alt属性获取
                        if not dish_name:
                            img_tag = link_tag.select_one('img')
                            if img_tag:
                                alt = img_tag.get('alt', '')
                                if alt:
                                    dish_name = self.clean_text(alt)
                        
                        # 4. 从链接文本获取
                        if not dish_name:
                            text = link_tag.get_text(strip=True)
                            if text and len(text) < 50:  # 避免过长的文本
                                dish_name = self.clean_text(text)
                        
                        break  # 找到第一个菜谱链接就停止

                if detail_url and dish_name:
                    full_url = urljoin(self.base_url, detail_url)

                    if full_url not in self.processed_urls:
                        dishes.append({
                            'name': dish_name,
                            'url': full_url
                        })
                        self.processed_urls.add(full_url)
                        print(f"  ✓ 找到菜谱: {dish_name}")

            except Exception as e:
                print(f"解析列表项出错: {e}")
                continue

        return dishes
    
    def parse_detail_page(self, html, dish_name):
        """解析详情页"""
        soup = BeautifulSoup(html, 'html.parser')
        detail = {
            'name': dish_name,
            'image': None,
            'effect': '',
            'ingredients': {
                'main': [],
                'auxiliary': [],
                'taste': {}
            },
            'steps': []
        }

        try:
            # 获取成品图
            img_div = soup.select_one('div.recipe_De_imgBox img')
            if img_div:
                img_url = img_div.get('src')
                if img_url:
                    image_filename = self.download_image(img_url, dish_name)
                    detail['image'] = image_filename

            # 获取功效
            effect_block = soup.select_one('blockquote.block_txt')
            if effect_block:
                effect_text = effect_block.get_text(strip=True)
                effect_text = effect_text.replace('"', '').replace('"', '').strip()
                detail['effect'] = self.clean_text(effect_text)

            # 获取主料
            main_fieldset = soup.find('fieldset', {'class': 'particulars'})
            if main_fieldset:
                legend = main_fieldset.find('legend')
                if legend and '主料' in legend.get_text():
                    main_items = main_fieldset.select('ul li')
                    for item in main_items:
                        name_span = item.select_one('span.category_s1')
                        amount_span = item.select_one('span.category_s2')

                        if name_span:
                            name_tag = name_span.select_one('b')
                            name = self.clean_text(name_tag.get_text() if name_tag else name_span.get_text())
                            amount = self.clean_text(amount_span.get_text()) if amount_span else ''

                            detail['ingredients']['main'].append({
                                'name': name,
                                'amount': amount
                            })

            # 获取辅料
            all_fieldsets = soup.find_all('fieldset', {'class': 'particulars'})
            for fieldset in all_fieldsets:
                legend = fieldset.find('legend')
                if legend and '辅料' in legend.get_text():
                    aux_items = fieldset.select('ul li')
                    for item in aux_items:
                        name_span = item.select_one('span.category_s1')
                        amount_span = item.select_one('span.category_s2')

                        if name_span:
                            name_tag = name_span.select_one('b')
                            name = self.clean_text(name_tag.get_text() if name_tag else name_span.get_text())
                            amount = self.clean_text(amount_span.get_text()) if amount_span else ''

                            detail['ingredients']['auxiliary'].append({
                                'name': name,
                                'amount': amount
                            })
                    break

            # 获取口味
            taste_div = soup.select_one('div.recipeCategory_sub_R.mt30')
            if taste_div:
                taste_items = taste_div.select('ul li')
                for item in taste_items:
                    value_span = item.select_one('span.category_s1')
                    label_span = item.select_one('span.category_s2')

                    if value_span and label_span:
                        label = self.clean_text(label_span.get_text())
                        value_tag = value_span.select_one('a')
                        value = self.clean_text(value_tag.get_text() if value_tag else value_span.get_text())
                        detail['ingredients']['taste'][label] = value

            # 获取做法步骤
            steps_div = soup.select_one('div.recipeStep')
            if steps_div:
                step_items = steps_div.select('ul li')
                for step in step_items:
                    step_word = step.select_one('div.recipeStep_word')
                    if step_word:
                        grey_div = step_word.select_one('div.grey')
                        if grey_div:
                            grey_div.decompose()

                        text = self.clean_text(step_word.get_text())
                        if text:
                            detail['steps'].append(text)

        except Exception as e:
            print(f"  ✗ 解析详情页出错: {e}")

        return detail
    
    def get_next_page_url(self, html, current_url):
        """获取下一页URL"""
        soup = BeautifulSoup(html, 'html.parser')
        
        # 尝试多种选择器查找下一页链接
        next_selectors = [
            'a.nextpage',
            'a[rel="next"]',
            'a:contains("下一页")',
            'a:contains("Next")',
            'div.page a:last-child'
        ]
        
        for selector in next_selectors:
            next_link = soup.select_one(selector)
            if next_link:
                next_url = next_link.get('href')
                if next_url:
                    full_url = urljoin(current_url, next_url)
                    print(f"找到下一页: {full_url}")
                    return full_url
        
        print("没有找到下一页链接")
        return None
    
    def crawl(self, start_url, max_pages=5):
        """主爬取函数"""
        all_data = []
        current_url = start_url
        page_num = 1
        
        # 先测试URL是否能访问
        print(f"\n测试URL: {current_url}")
        test_response = self.session.get(current_url, timeout=10)
        print(f"测试响应状态码: {test_response.status_code}")
        
        if test_response.status_code != 200:
            print(f"URL无法访问: {current_url}")
            print("请尝试以下URL:")
            print("1. https://home.meishichina.com/")
            print("2. https://www.meishichina.com/")
            print("3. https://home.meishichina.com/recipe/")
            return all_data
        
        while current_url and page_num <= max_pages:
            print(f"\n{'='*60}")
            print(f"正在爬取第 {page_num} 页")
            print(f"URL: {current_url}")
            print(f"{'='*60}")
            
            # 获取列表页
            html = self.get_page(current_url)
            if not html:
                print("获取列表页失败")
                break
            
            # 解析列表页
            dishes = self.parse_list_page(html)
            print(f"找到 {len(dishes)} 个菜谱")
            
            if not dishes:
                print("未找到菜谱，尝试其他选择器...")
                # 如果没找到，尝试直接查找所有菜谱链接
                soup = BeautifulSoup(html, 'html.parser')
                recipe_links = soup.select('a[href*="/recipe-"]')
                print(f"直接找到 {len(recipe_links)} 个菜谱链接")
                
                # 手动创建菜谱项
                for link in recipe_links[:20]:  # 限制数量避免太多
                    try:
                        href = link.get('href', '')
                        dish_name = link.get('title', '') or link.get_text(strip=True)
                        
                        if href and dish_name:
                            full_url = urljoin(self.base_url, href)
                            if full_url not in self.processed_urls:
                                dishes.append({
                                    'name': self.clean_text(dish_name),
                                    'url': full_url
                                })
                                self.processed_urls.add(full_url)
                    except:
                        continue
                
                print(f"处理后找到 {len(dishes)} 个菜谱")
            
            # 遍历每个菜谱
            for idx, dish in enumerate(dishes, 1):
                print(f"\n[{idx}/{len(dishes)}] 正在处理: {dish['name']}")
                
                # 获取详情页
                detail_html = self.get_page(dish['url'])
                if not detail_html:
                    print(f"  ✗ 获取详情页失败: {dish['url']}")
                    continue
                
                # 解析详情页
                detail_data = self.parse_detail_page(detail_html, dish['name'])
                detail_data['detail_url'] = dish['url']
                all_data.append(detail_data)
                
                print(f"  ✓ 完成: {detail_data['name']}")
                if detail_data.get('image'):
                    print(f"  ✓ 图片: {detail_data['image']}")
                
                # 随机延迟，避免请求过快
                time.sleep(random.uniform(1, 2))
            
            # 保存当前页面数据
            self.save_data(all_data, f'page_{page_num}')
            
            # 获取下一页URL
            current_url = self.get_next_page_url(html, current_url)
            if current_url:
                time.sleep(random.uniform(2, 3))
            else:
                print("\n没有更多页面了")
                break
            
            page_num += 1
        
        # 保存所有数据
        self.save_data(all_data, 'all_dishes')
        
        print(f"\n{'='*60}")
        print(f"爬取完成！")
        print(f"{'='*60}")
        print(f"总菜谱数: {len(all_data)}")
        print(f"{'='*60}")
        
        return all_data
    
    def save_data(self, data, filename):
        """保存数据为JSON"""
        filepath = os.path.join(self.json_dir, f'{filename}.json')
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"  💾 数据已保存: {filename}.json")


def test_urls():
    """测试不同的URL"""
    test_urls = [
        "https://home.meishichina.com/",
        "https://www.meishichina.com/",
        "https://home.meishichina.com/recipe/",
        "https://home.meishichina.com/recipe-list/",
        "https://home.meishichina.com/explore/",
        "https://home.meishichina.com/caipu/",  # 菜谱频道
    ]
    
    spider = MeishichinaSpider()
    
    for url in test_urls:
        print(f"\n测试URL: {url}")
        try:
            response = spider.session.get(url, timeout=10)
            print(f"状态码: {response.status_code}")
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                # 查找菜谱链接数量
                recipe_links = soup.select('a[href*="/recipe-"]')
                print(f"找到菜谱链接: {len(recipe_links)} 个")
                
                # 如果有菜谱链接，测试解析
                if recipe_links:
                    dishes = spider.parse_list_page(response.text)
                    print(f"解析出菜谱: {len(dishes)} 个")
                    
                    # 测试第一个菜谱的详情页
                    if dishes:
                        print(f"测试第一个菜谱: {dishes[0]['name']}")
                        detail_html = spider.get_page(dishes[0]['url'])
                        if detail_html:
                            detail = spider.parse_detail_page(detail_html, dishes[0]['name'])
                            print(f"详情页解析成功，步骤数: {len(detail['steps'])}")
                return url  # 返回第一个可用的URL
        except Exception as e:
            print(f"测试失败: {e}")
    
    return None


def main():
    print("\n" + "="*60)
    print("美食天下菜谱爬虫")
    print("="*60)
    
    # 测试不同的URL
    print("\n正在测试可用的URL...")
    usable_url = test_urls()
    
    if not usable_url:
        print("所有测试URL都不可用，网站可能已改版或需要特殊访问方式")
        usable_url = "https://home.meishichina.com/"
    
    print(f"\n使用URL: {usable_url}")
    
    # 获取用户输入
    start_url = input(f"请输入要爬取的URL (直接回车使用上面的URL): ").strip()
    if not start_url:
        start_url = usable_url
    
    max_pages_input = input("请输入要爬取的最大页数 (1-20，直接回车为3): ").strip()
    try:
        max_pages = int(max_pages_input) if max_pages_input else 3
        max_pages = max(1, min(20, max_pages))
    except:
        max_pages = 3
    
    # 创建爬虫实例
    spider = MeishichinaSpider()
    
    # 开始爬取
    data = spider.crawl(start_url, max_pages=max_pages)
    
    # 输出统计信息
    if data:
        print("\n" + "="*60)
        print("统计信息:")
        print(f"总菜谱数: {len(data)}")
        print(f"有图片: {sum(1 for d in data if d.get('image'))}")
        print(f"有功效: {sum(1 for d in data if d.get('effect'))}")
        print(f"有主料: {sum(1 for d in data if d.get('ingredients', {}).get('main'))}")
        print(f"有辅料: {sum(1 for d in data if d.get('ingredients', {}).get('auxiliary'))}")
        print(f"有步骤: {sum(1 for d in data if d.get('steps'))}")
        print("="*60)
    else:
        print("\n没有爬取到数据，请检查URL是否正确")


if __name__ == "__main__":
    main()