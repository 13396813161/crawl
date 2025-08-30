import requests
from bs4 import BeautifulSoup
import time
import random

# 更完整的请求头，模拟真实浏览器
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Cache-Control': 'max-age=0'
}

# 可选：代理池（需替换为有效代理）
proxies_list = [
    # 'http://ip:port',
    # 'https://ip:port',
]

def get_random_proxy():
    """随机获取一个代理（如果代理池不为空）"""
    if proxies_list:
        return random.choice(proxies_list)
    return None

def get_amazon_info(url, max_retries=3):
    """爬取亚马逊页面信息，返回商品列表，带重试机制"""
    retry_count = 0
    products_info = []  # 存储商品信息的列表
    
    while retry_count < max_retries:
        try:
            # 随机延迟1-3秒，避免固定间隔被识别
            time.sleep(random.uniform(1, 3))
            print('----------开始爬取----------')
            
            # 随机选择代理（可选）
            proxy = get_random_proxy()
            proxies = {'http': proxy, 'https': proxy} if proxy else None
            
            # 发送HTTP请求
            response = requests.get(url, headers=headers, proxies=proxies)
            print('----------已发送请求----------')
            response.raise_for_status()  # 检查HTTP状态码
            print('----------连接请求成功----------')
            
            # 解析HTML内容
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 定位商品列表容器（容错处理：如果容器不存在则跳过）
            products_container = soup.find('div', class_='s-main-slot s-result-list s-search-results sg-row')
            if not products_container:
                print("未找到商品列表容器，可能页面结构已变更")
                return None
            
            # 提取商品项
            products = products_container.find_all('div', attrs={'role': 'listitem'})
            if not products:
                print("当前页面未找到商品")
                return products_info
            
            # 遍历商品，提取信息
            for i, product in enumerate(products, 1):
                # 商品标题（容错处理）
                title_tag = product.find('h2', class_='a-size-base-plus a-spacing-none a-color-base a-text-normal')
                title = title_tag.get_text(strip=True) if title_tag else "无标题"
                
                # 商品价格（容错处理）
                price_tag = product.find('span', class_='a-price-whole')
                price = price_tag.get_text(strip=True) if price_tag else "无价格"
                price_fraction = product.find('span', class_='a-price-fraction')
                if price_fraction:
                    price += "." + price_fraction.get_text(strip=True)
                
                # 商品评分（容错处理）
                rating_tag = product.find('span', class_='a-icon-alt')
                rating = rating_tag.get_text(strip=True) if rating_tag else "无评分"
                
                # 评论数（容错处理）
                review_tag = product.find('span', class_='a-size-base s-underline-text')
                review_count = review_tag.get_text(strip=True) if review_tag else "无评论"
                
                # 存储商品信息
                product_data = {
                    '序号': i,
                    '标题': title,
                    '价格': price,
                    '评分': rating,
                    '评论数': review_count
                }
                products_info.append(product_data)
                
                # 打印信息
                print(f"序号: {i}")
                print(f"商品名称: {title}")
                print(f"价格: {price}")
                print(f"评分: {rating}")
                print(f"评论数: {review_count}")
                print("-" * 80)
            
            return products_info  # 成功爬取，返回商品列表
        
        except requests.exceptions.HTTPError as e:
            if response.status_code == 503:
                retry_count += 1
                print(f"服务器暂时不可用（503），正在进行第{retry_count}次重试...")
                time.sleep(5 * retry_count)  # 重试间隔递增
            else:
                print(f"HTTP错误: {e}（状态码：{response.status_code}）")
                break
        except requests.exceptions.ProxyError:
            retry_count += 1
            print(f"代理错误，正在进行第{retry_count}次重试...")
            time.sleep(3 * retry_count)
        except Exception as e:
            print(f"爬取过程中出现错误: {str(e)}")
            break
    
    print(f"达到最大重试次数({max_retries}次)，无法获取页面内容")
    return None

if __name__ == "__main__":
    print("开始爬取亚马逊商品信息...\n")
    
    # 爬取前2页的内容
    for page in range(1, 3):
        url = f'https://www.amazon.com/-/zh/s?i=computers-intl-ship&bbn=16225007011&rh=n%3A16225007011%2Cn%3A3012292011&page={page}&language=zh&qid=1755233721&xpid=LJJNQ1RhZRxIE&ref=sr_pg_{page}'
        print(f"正在爬取第{page}页: {url}")
        
        # 爬取当前页，最多尝试2次
        products = get_amazon_info(url)
        if not products:
            print(f"第{page}页首次爬取失败，尝试再次爬取...")
            products = get_amazon_info(url)
        
        if products:
            print(f"第{page}页共爬取到 {len(products)} 个商品\n")
        else:
            print(f"第{page}页爬取失败\n")
    
    print("爬取完成!")