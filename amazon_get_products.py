import requests
from bs4 import BeautifulSoup
import time
import random
from datetime import datetime
import os
import json
import re
import logging
import sys  # 添加 sys 模块用于命令行参数
import string
import hashlib
from urllib.parse import urlparse, urlencode, quote
# 修改导入方式
try:
    import pymysql
except RuntimeError as e:
    if "cryptography" in str(e):
        print("检测到缺少'cryptography'包，它是使用caching_sha2_password认证所必需的。")
        print("请通过以下命令安装：pip install cryptography")
        print("或者修改MySQL用户认证方式为mysql_native_password")
        exit(1)
    raise

# 修改 Elasticsearch 导入方式
from elasticsearch_dsl import Document, Date, Integer, Keyword, Text, connections
from elasticsearch_dsl import Index

# 添加命令行参数解析
import argparse

# 设置命令行参数解析
parser = argparse.ArgumentParser(description='亚马逊商品爬虫')
parser.add_argument('--ptype', type=str, required=True, help='商品类型参数 (如 fashion-womens-intl-ship)')
parser.add_argument('--bbn', type=str, required=True, help='BBIN 参数 (如 16225018011)')
parser.add_argument('--rh', type=str, required=True, help='RH 参数 (如 n%3A7141123011%2Cn%3A16225018011%2Cn%3A1040660)')
parser.add_argument('--cateid', type=str, required=True, help='cateid 参数 (如 2)')
parser.add_argument('--pages', type=str, required=True, help='pages 参数 (如 400)')
args = parser.parse_args()

# 使用命令行参数
PTYPE = args.ptype
BBN = args.bbn
RH = args.rh
CATEID = args.cateid
PAGES = args.pages

# Elasticsearch 配置
ES_HOST = "http://192.168.13.101:9200"  # Elasticsearch 服务器地址
ES_INDEX = "amazon_products"      # 索引名称
ES_USER = "elastic"                # 用户名
ES_PASSWORD = "elastic"     # 密码 - 替换为实际密码

# 创建products表的SQL语句（如果不存在）
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS ama_product (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    cate_id INT,
    asin VARCHAR(20) NOT NULL,
    title VARCHAR(500) NOT NULL,
    img_url VARCHAR(500),
    price VARCHAR(50),
    rating VARCHAR(20),
    sales varchar(50),
    page INT NOT NULL,
    ref VARCHAR(500),
    crawl_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_asin_page (asin, page)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# 定义 Elasticsearch DSL 文档模型
class ProductDocument(Document):
    asin = Keyword()
    title = Text(analyzer='ik_max_word', search_analyzer='ik_smart')
    price = Keyword()
    rating = Keyword()
    page = Integer()
    crawl_time = Date()
    url = Keyword()
    
    class Index:
        name = ES_INDEX
        settings = {
            'number_of_shards': 1,
            'number_of_replicas': 0
        }

# 创建 Elasticsearch 连接
def create_es_connection():
    """创建 Elasticsearch 连接"""
    logging.info("正在连接 Elasticsearch...")
    try:
        # 使用基本认证连接
        connections.create_connection(
            hosts=[ES_HOST],
            http_auth=(ES_USER, ES_PASSWORD),
            verify_certs=False,  # 开发环境可禁用证书验证
            timeout=30
        )
        
        # 检查连接
        if connections.get_connection().ping():
            logging.info("成功连接到 Elasticsearch")
            
            # 创建索引（如果不存在）
            create_es_index()
                
            return True
        else:
            logging.error("Elasticsearch 连接失败")
            return False
            
    except Exception as e:
        logging.error(f"Elasticsearch 连接错误: {e}")
        return False

def create_es_index():
    """创建 Elasticsearch 索引"""
    # 创建索引对象
    idx = Index(ES_INDEX)
    
    # 如果索引不存在，则创建
    if not idx.exists():
        # 设置映射和配置
        idx.settings(
            number_of_shards=1,
            number_of_replicas=0
        )
        
        # 定义映射
        idx.document(ProductDocument)
        
        try:
            # 创建索引
            idx.create()
            logging.info(f"成功创建索引: {ES_INDEX}")
        except Exception as e:
            logging.error(f"创建索引失败: {e}")
    else:
        logging.info(f"索引 {ES_INDEX} 已存在")

def create_database_connection():
    """创建数据库连接"""
    logging.info("数据库连接启动")
    try:
        logging.info("数据库创建连接")
        # 添加connect_timeout参数
        connection = pymysql.connect(
            host='127.0.0.1',
            database='ry',
            user='root',
            password='root',
            port=3306,
            connect_timeout=10  # 添加连接超时设置
        )
        logging.info("pymysql 连接成功！")
        
        # 创建表
        cursor = connection.cursor()
        cursor.execute(CREATE_TABLE_SQL)
        connection.commit()
        cursor.close()
        return connection
    except pymysql.Error as e:  # 使用 pymysql.Error
        logging.error(f"数据库连接错误: {e}")
        # 提供更详细的解决方案
        if "caching_sha2_password" in str(e):
            logging.error("解决方案:")
            logging.error("1. 安装cryptography包: pip install cryptography")
            logging.error("2. 或者在MySQL中修改用户认证方式:")
            logging.error("   ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'root';")
            logging.error("   FLUSH PRIVILEGES;")
        return None

def save_product_to_es(product_data, page, cateId):
    """将商品数据保存到 Elasticsearch"""
    try:
        # 创建文档对象
        doc = ProductDocument(
            asin=product_data.get('asin', ''),
            title=product_data.get('title', ''),
            price=product_data.get('price', ''),
            rating=product_data.get('rating', ''),
            imgUrl=product_data.get('img_url', ''),
            cateId=cateId,
            page=page,
            crawl_time=datetime.utcnow(),
            url=f"https://www.amazon.com/dp/{product_data.get('asin', '')}"
        )
        
        # 使用 asin 作为唯一 ID
        doc.meta.id = product_data.get('asin', '')
        
        # 保存文档
        doc.save()
        
        logging.info(f"商品 {doc.asin} 已保存到 Elasticsearch")
        return True
        
    except Exception as e:
        logging.error(f"保存到 Elasticsearch 失败: {e}")
        return False

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('amazon_crawler.log'),
        logging.StreamHandler()
    ]
)
def save_product_to_db(connection, product_data, page, ref):
    """将商品数据保存到数据库"""
    if connection is None:
        logging.warning("数据库连接不可用，跳过保存")
        return False
    
    # 首先查询该asin是否已存在
    check_query = "SELECT 1 FROM ama_product WHERE asin = %s LIMIT 1"

    # 假设conn是数据库连接对象，data是包含要操作的数据的元组
    asin = product_data.get('asin', ''),  # 获取asin值
    try:
        cursor = connection.cursor()

        # 检查记录是否存在
        cursor.execute(check_query, (asin,))
        exists = cursor.fetchone() is not None
        if exists:
            # 如果存在则更新
            update_query = """
                UPDATE ama_product SET
                    title = %s,
                    price = %s,
                    rating = %s,
                    ratnum = %s,
                    sales = %s,
                    page = %s,
                    cate_id = %s,
                    img_url = %s,
                    ref = %s,
                    crawl_time = CURRENT_TIMESTAMP
                WHERE asin = %s
            """
            # 注意参数顺序：除了最后一个是WHERE条件的asin，前面是更新字段的参数
            update_data = (
                product_data.get('title', ''),
                product_data.get('price', ''),
                product_data.get('rating', ''),   
                product_data.get('ratnum', ''),   
                product_data.get('sales', ''),
                page,
                product_data.get('cate_id', ''),
                product_data.get('img_url', ''),
                ref,
                product_data.get('asin', '')
            )
            cursor.execute(update_query, update_data)
        else:
            insert_query = """
            INSERT INTO ama_product (asin, title, price, rating, ratnum, sales, page, cate_id, img_url, ref)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE 
                title = VALUES(title),
                price = VALUES(price),
                rating = VALUES(rating),
                ratnum = VALUES(ratnum),
                sales = VALUES(sales),
                cate_id = VALUES(cate_id),
                img_url = VALUES(img_url),
                ref = VALUES(ref),
                crawl_time = CURRENT_TIMESTAMP
            """
            
            # 准备数据
            data = (
                product_data.get('asin', ''),
                product_data.get('title', ''),
                product_data.get('price', ''),
                product_data.get('rating', ''),   
                product_data.get('ratnum', ''),   
                product_data.get('sales', ''),
                page,
                product_data.get('cate_id', ''),
                product_data.get('img_url', ''),
                ref
            )
            cursor.execute(insert_query, data)
        connection.commit()
        return True
    except pymysql.Error as e:  # 使用 pymysql.Error
        logging.error(f"数据库保存错误: {e}")
        return False
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()

# 更全面的User-Agent列表（涵盖不同浏览器/设备）
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:119.0) Gecko/20100101 Firefox/119.0',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:118.0) Gecko/20100101 Firefox/118.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36',
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (iPad; CPU OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1',
    'Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36 Edg/117.0.2045.60',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15'
]

# 代理列表 - 请替换为实际可用的代理
PROXIES = [
    'https://liurd_0-zone-resi-region--st--city--supplier-4-session-hVeb-sessionTime-0:LRD_0332_322@blurpath.net:15137'
    # 示例:
    #'https://blurpath.net:15135:liurd_0:LRD_0332_322'
    # 'http://45.76.102.33:3128',
    # 更多代理...
]

# 配置文件路径
COOKIE_FILE = 'amazon_cookies.json'
USER_DATA_DIR = 'user_data'

# 创建用户数据目录
if not os.path.exists(USER_DATA_DIR):
    os.makedirs(USER_DATA_DIR)

# 浏览器指纹生成
def generate_browser_fingerprint():
    """生成浏览器指纹信息"""
    return {
        'device_memory': random.choice([4, 8, 16]),
        'hardware_concurrency': random.choice([2, 4, 8]),
        'screen_resolution': random.choice(['1920x1080', '2560x1440', '1366x768']),
        'timezone': random.choice(['America/New_York', 'Europe/London', 'Asia/Shanghai']),
        'platform': random.choice(['Win32', 'MacIntel', 'Linux x86_64']),
        'languages': random.choice(['en-US,en', 'zh-CN,zh', 'es-ES,es']),
        'webgl_vendor': random.choice(['Google Inc. (NVIDIA)', 'Intel Inc.', 'AMD']),
        'canvas_hash': hashlib.md5(str(random.random()).encode()).hexdigest()[:16]
    }

def load_cookies():
    """加载保存的Cookie"""
    cookie_path = os.path.join(USER_DATA_DIR, COOKIE_FILE)
    if os.path.exists(cookie_path):
        try:
            with open(cookie_path, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_cookies(cookies):
    """保存Cookie到文件"""
    cookie_path = os.path.join(USER_DATA_DIR, COOKIE_FILE)
    with open(cookie_path, 'w') as f:
        json.dump(cookies, f)

def get_random_headers(referer=None, host="www.amazon.com", fingerprint=None):
    """生成更真实的请求头，包含浏览器指纹"""
    headers = {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
        'Accept-Language': fingerprint['languages'] if fingerprint else 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Cache-Control': 'max-age=0',
        'DNT': '1',  # Do Not Track
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Fetch-User': '?1',
        'TE': 'trailers',
        'Host': host,
        'Pragma': 'no-cache',
        'X-Requested-With': 'XMLHttpRequest',
        'X-Forwarded-For': f"{random.randint(11, 191)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}"
    }
    
    # 添加浏览器指纹头
    if fingerprint:
        headers['Device-Memory'] = str(fingerprint['device_memory'])
        headers['Viewport-Width'] = str(random.randint(1200, 1920))
        headers['Sec-CH-UA'] = '"Chromium";v="118", "Google Chrome";v="118", "Not=A?Brand";v="99"'
        headers['Sec-CH-UA-Mobile'] = '?0'
        headers['Sec-CH-UA-Platform'] = f'"{fingerprint["platform"]}"'
        headers['Sec-CH-UA-Platform-Version'] = '14.0.0'
        headers['Sec-CH-UA-Full-Version-List'] = headers['Sec-CH-UA']
    
    # 添加Referer
    if referer:
        headers['Referer'] = referer
    
    return headers

def detect_captcha(soup):
    """检测是否出现验证码页面"""
    # 检查验证码标题
    captcha_title = soup.find('title')
    if captcha_title and any(word in captcha_title.get_text().lower() for word in ['captcha', 'robot', 'verification', 'challenge']):
        return True
    
    # 检查验证码表单
    captcha_form = soup.find('form', action=lambda x: x and 'captcha' in x.lower())
    if captcha_form:
        return True
    
    # 检查验证码图片
    captcha_img = soup.find('img', alt=lambda x: x and 'captcha' in x.lower())
    if captcha_img:
        return True
    
    # 检查验证码输入框
    captcha_input = soup.find('input', id=lambda x: x and 'captcha' in x.lower())
    if captcha_input:
        return True
    
    # 检查机器人检测文本
    robot_text = soup.find(text=re.compile(r'[Ss]orry.*[Rr]obot'))
    if robot_text:
        return True
    
    return False

def get_proxy():
    """从代理池中获取随机代理"""
    if PROXIES:
        return random.choice(PROXIES)
    return None

def simulate_user_behavior(session, url, referer=None, fingerprint=None):
    """模拟用户浏览行为"""
    try:
        # 随机延迟
        delay = random.uniform(3, 10)
        logging.info(f"模拟用户行为: 等待{delay:.2f}秒")
        time.sleep(delay)
        
        # 生成请求头
        headers = get_random_headers(referer=referer, fingerprint=fingerprint)
        
        # 获取代理
        proxy = get_proxy()
        proxies = {'http': proxy, 'https': proxy} if proxy else None
        
        # 发送请求
        response = session.get(
            url, 
            headers=headers, 
            timeout=25,
            proxies=proxies,
            allow_redirects=True
        )
        
        # 检查状态码
        if response.status_code != 200:
            logging.warning(f"模拟行为请求状态异常: {response.status_code} for {url}")
            return False
        
        # 保存Cookie
        save_cookies(session.cookies.get_dict())
        
        return True
    except Exception as e:
        logging.error(f"模拟用户行为失败: {str(e)}")
        return False

def get_amazon_info(url, session, max_retries=3, fingerprint=None, page=1, cateId=0, ref=''):
    """强化重试策略和请求模拟"""
    retry_count = 0
    referer = "https://www.amazon.com/"
    host = urlparse(url).netloc
    
    while retry_count < max_retries:
        try:
            # 更长的随机延迟（7-25秒），模拟人类缓慢浏览
            delay = random.uniform(7, 25)
            logging.info(f"等待{delay:.2f}秒后发送请求...")
            time.sleep(delay)
            
            # 生成请求头
            headers = get_random_headers(referer=referer, host=host, fingerprint=fingerprint)
            
            # 添加必要的Cookie
            cookies = load_cookies()
            if cookies:
                session.cookies.update(cookies)
            
            # 获取代理
            proxy = get_proxy()
            proxies = {'http': proxy, 'https': proxy} if proxy else None
            
            # 发送请求
            response = session.get(
                url, 
                headers=headers, 
                timeout=30,
                proxies=proxies,
                allow_redirects=True
            )
            
            # 检查状态码
            logging.info(f"服务器响应状态码: {response.status_code}")
            
            # 处理重定向
            if response.history:
                logging.info(f"请求被重定向: {len(response.history)}次")
                for i, resp in enumerate(response.history, 1):
                    logging.info(f"重定向 {i}: {resp.status_code} => {resp.url}")
            
            response.raise_for_status()
            
            # 解析页面
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 检测验证码
            if detect_captcha(soup):
                logging.error("检测到验证码页面！需要手动解决验证码问题。")
                # 保存验证码页面
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"captcha_page_{timestamp}.html"
                with open(os.path.join(USER_DATA_DIR, filename), 'w', encoding='utf-8') as f:
                    f.write(response.text)
                return False
            
            # 保存更新的Cookie
            save_cookies(session.cookies.get_dict())
            
            # 尝试多种商品容器选择器
            products = []
            
            # 选择器1：使用data-component-type属性
            #products = soup.find_all('div', {'data-component-type': 's-search-result'})
            #products = soup.find_all('div', {'role': 'listitem'})
            products = soup.find('div', class_='s-main-slot s-result-list s-search-results sg-row').find_all('div', attrs={'role': 'listitem'})
            # 选择器2：使用data-asin属性
            if not products:
                products = soup.find_all('div', {'data-asin': True})
                # 过滤掉没有标题的商品
                products = [p for p in products if p.find('h2')]
            
            # 选择器3：使用特定类名
            if not products:
                products = soup.select('div.s-result-item')
            
            if not products:
                # 将响应内容保存到文件以便调试
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"amazon_error_{timestamp}.html"
                with open(os.path.join(USER_DATA_DIR, filename), 'w', encoding='utf-8') as f:
                    f.write(response.text)
                logging.error(f"未找到商品，可能页面结构变更或被限制。已保存页面到 {filename}")
                return False
            
            # 提取并打印商品信息
            #记录获取到的products长度
            products_len = len(products)
            logging.info(f"找到 {len(products)} 个商品")
            for i, product in enumerate(products[:products_len], 1):  # 只处理前3个商品
                try:
                    # 提取标题
                    title = "未找到标题"
                    title_el = product.find('h2')
                    if title_el:
                        title_span = title_el.find('span')
                        if title_span:
                            title = title_span.get_text(strip=True)
                    
                    # 提取ASIN
                    asin = product.get('data-asin', '未知ASIN')
                    
                    # 提取价格
                    price = "未知价格"
                    # price_el = product.find('span', class_='a-price')
                    # if price_el:
                    #     whole = price_el.find('span', class_='a-price-whole')
                    #     fraction = price_el.find('span', class_='a-price-fraction')
                    #     if whole and fraction:
                    #         price = f"${whole.get_text(strip=True)}.{fraction.get_text(strip=True)}"
                    price_el = product.find('span', class_='a-price')
                    if price_el:
                        whole = price_el.find('span', class_='a-offscreen')
                        if whole:
                            price = whole.get_text(strip=True)
                    # 提取评分
                    rating = "无评分"
                    rating_el = product.find('span', class_='a-icon-alt')
                    if rating_el:
                        rating = rating_el.get_text(strip=True).split()[0]
                    # 评分人数
                    ratnum = "无评分人数"
                    ratnum_el = product.find('span', attrs={'data-component-type': 's-client-side-analytics'})
                    if ratnum_el:
                        ratnum_c = ratnum_el.find('span', attrs={'aria-hidden': 'true'})
                        if ratnum_c:
                            ratnum = ratnum_c.get_text(strip=True)
                    # 销量
                    sales = "无销量"
                    sales_el = product.find('div', attrs={'data-cy':'reviews-block'})
                    if sales_el:
                        sales_el_c = sales_el.find('div',class_='a-row a-size-base')
                        if sales_el_c:
                            sales = sales_el_c.get_text(strip=True)
                    # 提取商品图片
                    image = "未知图片"
                    image_url = product.find('img', class_='s-image')
                    if image_url:
                        image = image_url.get('src')
                    logging.info(f"商品{i} [ASIN: {asin}]:")
                    logging.info(f"标题: {title}")
                    logging.info(f"价格: {price}")
                    logging.info(f"评分: {rating}")
                    logging.info(f"评分人数: {ratnum}")
                    logging.info(f"销量: {sales}")
                    logging.info(f"商品图: {image}")
                    logging.info("-" * 60)
                    # 创建商品数据字典
                    product_data = {
                        'asin': asin,
                        'title': title,
                        'price': price,
                        'rating': rating,
                        'ratnum': ratnum.replace("(", "").replace(")", ""),
                        'sales': sales,
                        'img_url': image,
                        'cate_id': cateId
                    }
                    # 保存到数据库
                    if db_connection:
                        if product_data.get('title') != '未找到标题':
                            if save_product_to_db(db_connection, product_data, page, ref):
                                logging.info(f"商品{asin}已保存到数据库")
                            else:
                                logging.warning(f"商品{asin}保存到数据库失败")
                    # 保存到 Elasticsearch
                    if product_data.get('title') != '未找到标题':
                        save_product_to_es(product_data, page, cateId)
                except Exception as e:
                    logging.error(f"处理商品{i}时出错: {str(e)}")
            
            return True
        
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code if hasattr(e, 'response') else None
            if status_code == 503:
                retry_count += 1
                # 指数退避+随机延迟
                wait_time = (3 ** retry_count) + random.uniform(10, 25)
                logging.warning(f"HTTP 503 错误，第{retry_count}次重试，等待{wait_time:.2f}秒...")
                time.sleep(wait_time)
                
                # 轮换User-Agent
                random.shuffle(USER_AGENTS)
            else:
                logging.error(f"HTTP错误 {status_code if status_code else ''}: {str(e)}")
                retry_count += 1
        except requests.exceptions.RequestException as e:
            logging.error(f"请求错误: {str(e)}")
            retry_count += 1
            wait_time = (2 ** retry_count) + random.uniform(10, 20)
            logging.warning(f"第{retry_count}次重试，等待{wait_time:.2f}秒...")
            time.sleep(wait_time)
        except Exception as e:
            logging.error(f"爬取错误: {str(e)}")
            retry_count += 1
            wait_time = (2 ** retry_count) + random.uniform(10, 20)
            logging.warning(f"第{retry_count}次重试，等待{wait_time:.2f}秒...")
            time.sleep(wait_time)
    
    logging.error(f"达到最大重试次数({max_retries})，爬取失败")
    return False

def warm_up_session(session, fingerprint):
    """增强版会话预热，模拟真实用户行为链"""
    try:
        logging.info("开始高级会话预热：模拟真实用户行为链...")
        
        # 1. 访问主页
        home_url = "https://www.amazon.com/"
        simulate_user_behavior(session, home_url, fingerprint=fingerprint)
        
        # 2. 搜索一些随机商品
        search_terms = ['laptop', 'headphones', 'smartphone', 'book']
        for term in random.sample(search_terms, 2):
            search_url = f"https://www.amazon.com/s?k={quote(term)}"
            simulate_user_behavior(session, search_url, referer=home_url, fingerprint=fingerprint)
            
            # 3. 随机点击一个商品
            try:
                response = session.get(search_url, timeout=15)
                soup = BeautifulSoup(response.text, 'html.parser')
                products = soup.select('div[data-asin]')
                if products:
                    product = random.choice(products[:5])
                    asin = product.get('data-asin')
                    if asin:
                        product_url = f"https://www.amazon.com/dp/{asin}"
                        simulate_user_behavior(session, product_url, referer=search_url, fingerprint=fingerprint)
                        
                        # 4. 查看商品详情页
                        time.sleep(random.uniform(4, 8))
            except:
                pass
        
        # 5. 访问今日交易
        deals_url = "https://www.amazon.com/gp/goldbox"
        simulate_user_behavior(session, deals_url, referer=home_url, fingerprint=fingerprint)
        
        # 6. 浏览一些类别
        categories = [
            "https://www.amazon.com/Best-Sellers/zgbs",
            "https://www.amazon.com/gp/new-releases",
            "https://www.amazon.com/gp/most-wished-for"
        ]
        for category in random.sample(categories, 2):
            simulate_user_behavior(session, category, referer=deals_url, fingerprint=fingerprint)
        
        logging.info("高级会话预热完成，Cookie已保存。")
        return True
    except Exception as e:
        logging.error(f"预热会话时出错: {e}")
        return False

def generate_random_string(length=13):
    """生成指定长度的随机字母字符串"""
    return ''.join(random.choices(string.ascii_letters, k=length))
def generate_amazon_url(ptype, bbn, xpid, rh, page=1):
    """生成亚马逊搜索URL（避免可疑参数）"""
    #https://www.amazon.com/s?i=specialty-aps&bbn=16225007011&rh=n%3A16225007011%2Cn%3A3011391011&language=zh&ref=nav_em__nav_desktop_sa_intl_laptop_accessories_0_2_7_7
    #https://www.amazon.com/-/zh/s?i=computers-intl-ship&bbn=16225007011&rh=n%3A16225007011%2Cn%3A3011391011&language=zh&qid=1755265331&xpid=bIF8OjWgRDvg_&ref=sr_pg_1
    #https://www.amazon.com/-/zh/s?i=fashion-womens-intl-ship&bbn=16225018011&rh=n%3A7141123011%2Cn%3A16225018011%2Cn%3A1040660&language=zh&qid=1755265893&xpid=QQpdlmzyhjmL3&ref=sr_pg_1
    base_url = "https://www.amazon.com/s"

    params = {
        'i': ptype,
        'bbn': bbn,
        'rh': rh.replace('%2C', ',').replace('%3A', ':'),
        'language': 'zh',
        'ref': f'sr_pg_{page}',
        'xpid': xpid,
        'qid': int(time.time())
    }
    if page > 1:
        params = {
            'i': ptype,
            'bbn': bbn,
            'rh': rh.replace('%2C', ',').replace('%3A', ':'),
            'page': page,
            'language': 'zh',
            'ref': f'sr_pg_{page}',
            'xpid': xpid,
            'qid': int(time.time())
        }
    return f"{base_url}?{urlencode(params)}"

def rotate_proxies():
    """轮换代理列表顺序"""
    random.shuffle(PROXIES)
    logging.info(f"代理池已轮换，当前代理数量: {len(PROXIES)}")

if __name__ == "__main__":
    logging.info("开始爬取亚马逊商品 - 终极解决方案")
    
    # 创建数据库连接
    db_connection = create_database_connection()
    
    # 创建 Elasticsearch 连接
    es_connected = create_es_connection()

    # 生成浏览器指纹
    fingerprint = generate_browser_fingerprint()
    logging.info(f"生成浏览器指纹: {json.dumps(fingerprint, indent=2)}")
    
    # 创建会话
    session = requests.Session()
    
    # 配置会话
    session.headers.update({'Accept-Encoding': 'gzip, deflate, br'})
    
    # 轮换代理
    if PROXIES:
        rotate_proxies()
    
    # 高级预热会话
    warm_up_session(session, fingerprint)
    
    # 使用命令行参数
    logging.info(f"使用商品类型参数: ptype={PTYPE}, bbn={BBN}, rh={RH}")
    
    xpid = generate_random_string(13)
    # 爬取前3页
    for page in range(1, int(PAGES)+1):
        # 生成URL
        url = generate_amazon_url(PTYPE, BBN, xpid, RH, page)
        logging.info(f"\n===== 爬取第{page}页: {url} =====")
        
        # 执行爬取
        success = get_amazon_info(url, session, max_retries=3, fingerprint=fingerprint, page=page, cateId=CATEID, ref=RH)
        
        if not success:
            logging.warning(f"第{page}页首次失败，尝试终极重试策略...")
            # 终极重试策略
            time.sleep(random.uniform(30, 60))
            
            # 轮换代理
            if PROXIES:
                rotate_proxies()
            
            # 生成新的浏览器指纹
            fingerprint = generate_browser_fingerprint()
            logging.info(f"生成新的浏览器指纹: {json.dumps(fingerprint, indent=2)}")
            
            # 创建新会话
            session = requests.Session()
            session.headers.update({'Accept-Encoding': 'gzip, deflate, br'})
            
            # 预热新会话
            warm_up_session(session, fingerprint)
            
            # 再次尝试
            get_amazon_info(url, session, max_retries=3, fingerprint=fingerprint, page=page, cateId=CATEID,ref=RH)
    
    # 爬取结束后关闭数据库连接
    if db_connection:
        try:
            db_connection.close()
            logging.info("数据库连接已关闭")
        except pymysql.Error:
            pass
    
    logging.info("\n爬取结束!")