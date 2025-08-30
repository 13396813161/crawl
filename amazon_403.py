import requests
import time
import random
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
from csv import writer
import os

# 反反爬核心配置
def get_random_headers():
    """动态生成浏览器指纹，避免被识别为爬虫"""
    ua = UserAgent()
    headers = {
        "User-Agent": ua.random,  # 随机浏览器标识
        "Accept-Language": "en-US,en;q=0.9",  # 英文语言偏好（模拟真实用户）
        "Referer": "https://www.amazon.com/",  # 伪造来源页面
        "DNT": "1",  # 禁用追踪
        "Upgrade-Insecure-Requests": "1"
    }
    return headers

def get_proxy():
    """代理IP配置（需替换为实际代理，否则可能被亚马逊封IP）"""
    # 免费代理示例（不稳定，建议用付费服务如Luminati）
    free_proxies = [
        "http://203.189.156.71:80",
        "http://45.77.99.210:8080"
    ]
    return {"http": random.choice(free_proxies), "https": random.choice(free_proxies)}

def scrape_amazon_product(url):
    """爬取单件商品数据，内置反反爬策略"""
    try:
        # 1. 动态请求头 + 代理IP
        response = requests.get(
            url,
            headers=get_random_headers(),
            proxies=get_proxy(),  # 注释此行可跳过代理
            timeout=15  # 避免长时等待
        )
        
        # 2. 响应状态检查
        if response.status_code != 200:
            print(f"请求失败，状态码: {response.status_code}")
            return None
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 3. 数据提取（注意：亚马逊页面结构可能变动，需自行调整选择器）
        title_elem = soup.select_one("#productTitle")
        price_elem = soup.select_one(".a-price .a-offscreen")
        rating_elem = soup.select_one("#acrPopover span.a-icon-alt")
        
        # 4. 数据清洗与异常处理
        title = title_elem.get_text(strip=True) if title_elem else "N/A"
        price = price_elem.get_text(strip=True) if price_elem else "N/A"
        rating = rating_elem.get_text(strip=True).split()[0] if rating_elem else "N/A"
        
        return {"title": title, "price": price, "rating": rating}
    
    except Exception as e:
        print(f"发生错误: {e}")
        return None

def save_to_csv(data, filename="amazon_products.csv"):
    """保存数据到CSV文件"""
    file_exists = os.path.isfile(filename)
    with open(filename, "a", newline="", encoding="utf-8") as f:
        csv_writer = writer(f)
        if not file_exists:
            csv_writer.writerow(["商品名称", "价格", "评分"])  # 写入表头
        csv_writer.writerow([data["title"], data["price"], data["rating"]])

# 主程序
if __name__ == "__main__":
    # 示例商品URL（替换为你想爬的商品链接）
    product_urls = [
        "https://www.amazon.com/dp/B08N5KWB9H",  # 耳机
        "https://www.amazon.com/dp/B07DJD1RT3"   # 键盘
    ]
    
    for url in product_urls:
        print(f"正在爬取: {url}")
        product_data = scrape_amazon_product(url)
        
        if product_data:
            print(f"成功获取数据: {product_data['title'][:30]}... | 价格: {product_data['price']}")
            save_to_csv(product_data)
        
        # 5. 请求间隔控制（关键反反爬！）
        delay = random.uniform(2, 5)  # 随机等待2~5秒
        print(f"等待{delay:.1f}秒后继续...")
        time.sleep(delay)