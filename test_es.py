
from elasticsearch_dsl import connections, Document, Text, Search
from elasticsearch import Elasticsearch

# 1. 建立连接

connections.create_connection(
    hosts=['http://192.168.13.101:9200'],
    timeout=20,
    http_auth=('elastic', 'elastic')  # 若启用安全认证
)

# 2. 定义文档模型
class Article(Document):
    title = Text(analyzer='standard')
    content = Text(analyzer='english')
    
    class Index:
        name = 'test_articles'
        settings = {
            "number_of_shards": 1,
            "number_of_replicas": 0
        }

# 3. 测试连接和基本操作
def test_connection():
    # 检查连接状态
    if connections.get_connection().ping():
        print("✅ Elasticsearch连接成功")
        
        # 创建索引（如果不存在）
        Article.init()
        print("🔄 已创建/更新索引映射")
        
        # 测试文档操作
        doc = Article(
            title="Elasticsearch DSL测试", 
            content="这是通过Python DSL库创建的测试文档"
        )
        doc.save()
        print("📄 测试文档已保存")
        print("📄 测试一下git版本提交功能")
        print("目前所处的分支是dev分支")
        # 执行搜索
        s = Search(index='test_articles').query("match", title="测试")
        response = s.execute()
        print(f"🔍 找到 {response.hits.total.value} 条匹配结果")
        
        # 清理测试数据
        Article._index.delete()
        print("🧹 已清理测试索引")
    else:
        print("❌ Elasticsearch连接失败")

if __name__ == '__main__':
    test_connection()
