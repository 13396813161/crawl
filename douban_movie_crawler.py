import requests
from bs4 import BeautifulSoup
import time

def get_movie_info(url):
    # 设置请求头，模拟浏览器访问
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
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
        movie_list = soup.find('ol', class_='grid_view').find_all('li')
        
        for movie in movie_list:
            # 提取电影名称
            title = movie.find('span', class_='title').text
            
            # 提取评分
            rating = movie.find('span', class_='rating_num').text
            
            # 提取评价人数
            comment_count = movie.find('div', class_='bd').find('div').find_all('span')[-1].text
            
            # 提取电影简介
            quote_tag = movie.find('span', class_='inq')
            quote = quote_tag.text if quote_tag else '无简介'
            
            # 打印提取的信息
            print(f"电影名称: {title}")
            print(f"评分: {rating}")
            print(f"评价人数: {comment_count}")
            print(f"简介: {quote}")
            print("-" * 50)
            
    except Exception as e:
        print(f"爬取过程中出现错误: {e}")

if __name__ == "__main__":
    print("开始爬取豆瓣电影Top250...\n")
    
    # 爬取前3页的内容
    for page in range(3):
        start = page * 25
        url = f'https://movie.douban.com/top250?start={start}&filter='
        print(f"正在爬取第{page+1}页: {url}")
        get_movie_info(url)
        
        # 每爬完一页，暂停2秒，避免请求过于频繁
        time.sleep(2)
    
    print("\n爬取完成!")
