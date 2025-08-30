import requests
from bs4 import BeautifulSoup
import time

def get_product_info(url):
    # 设置请求头，模拟浏览器访问
    headers22 = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Cache-Control': 'max-age=0'
    }
    try:
        # 发送HTTP请求
        response = requests.get(url, headers=headers)
        # 检查请求是否成功
        response.raise_for_status()
        
        # 解析HTML内容
        soup = BeautifulSoup(response.text, 'html.parser')
        #print("soup:"+soup)
        # 找到所有电影条目
        product_list = soup.find('div', class_='s-main-slot s-result-list s-search-results sg-row').find_all('div', attrs={'role': 'listitem'})
        #find('div', role_='listitem')
        #print(product_list)
        
        for product in product_list:
            
            # 提取电影名称
            #title = product.find('span', class_='title').text
            
            # 提取评分
            #rating = product.find('span', class_='rating_num').text
            
            # 提取评价人数
            #comment_count = product.find('div', class_='bd').find('div').find_all('span')[-1].text
            
            # 提取电影简介
            #quote_tag = product.find('span', class_='inq')
            #quote = quote_tag.text if quote_tag else '无简介'
            title = product.find('h2', class_='a-size-base-plus a-spacing-none a-color-base a-text-normal').find('span').text
            
            # 打印提取的信息
            print(f"产品名称: {title}")
            #print(f"评分: {rating}")
            #print(f"评价人数: {comment_count}")
            #print(f"简介: {quote}")
            #print("-" * 50)
            
    except Exception as e:
        print(f"爬取过程中出现错误: {e}")

if __name__ == "__main__":
    print("开始爬取豆瓣电影Top250...\n")
    
    # 爬取前3页的内容
    for page in range(1,2):
        start = page * 24
        url = f'https://www.amazon.com/s?i=fashion-womens-intl-ship&bbn=16225018011&rh=n%3A7141123011%2Cn%3A16225018011%2Cn%3A1040660&page=2&language=zh&qid=1755260152&xpid=1UrKff0rCwt7b&ref=sr_pg_2'
        print(f"正在爬取第{page}页: {url}")
        get_product_info(url)
        
        # 每爬完一页，暂停2秒，避免请求过于频繁
        time.sleep(2)
    
    print("\n爬取完成!")
