#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
用户行为分析 - Spark批处理任务
分析用户行为数据，生成用户画像和推荐特征
"""

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, count, sum, avg, max, min, datediff, current_date,
    row_number, dense_rank, percent_rank, udf, when, lit,
    collect_list, struct, explode, array, concat_ws, regexp_replace,
    to_date, to_timestamp, unix_timestamp, from_unixtime,
    window, hour, dayofweek, month, year, quarter
)
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, 
    DoubleType, LongType, TimestampType, ArrayType, MapType
)
from pyspark.sql.window import Window
from pyspark.ml.feature import StringIndexer, OneHotEncoder, VectorAssembler, StandardScaler
from pyspark.ml.clustering import KMeans
from pyspark.ml.recommendation import ALS
from pyspark.ml.evaluation import RegressionEvaluator, ClusteringEvaluator
import redis
import json
import os
from datetime import datetime, timedelta
import numpy as np

class UserBehaviorAnalysis:
    """用户行为分析类"""
    
    def __init__(self, spark_session=None):
        self.spark = spark_session or self._create_spark_session()
        self.redis_client = self._init_redis()
        
    def _create_spark_session(self):
        """创建Spark会话"""
        return SparkSession.builder \
            .appName("ElderlyCare-UserBehaviorAnalysis") \
            .config("spark.sql.adaptive.enabled", "true") \
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
            .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
            .config("spark.sql.execution.arrow.pyspark.enabled", "true") \
            .config("spark.jars.packages", "mysql:mysql-connector-java:8.0.33") \
            .getOrCreate()
    
    def _init_redis(self):
        """初始化Redis连接"""
        return redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', ''),
            db=int(os.getenv('REDIS_DB', 0)),
            decode_responses=True
        )
    
    def load_user_orders(self, start_date=None, end_date=None):
        """从MySQL加载用户订单数据"""
        jdbc_url = f"jdbc:mysql://{os.getenv('MYSQL_HOST')}:{os.getenv('MYSQL_PORT')}/elderly_care_db"
        connection_properties = {
            "user": os.getenv('MYSQL_USER'),
            "password": os.getenv('MYSQL_PASSWORD'),
            "driver": "com.mysql.cj.jdbc.Driver"
        }
        
        # 加载订单数据
        orders_query = """
            (SELECT o.id, o.user_id, o.service_id, o.status, 
                    o.total_amount, o.appointment_date, o.created_at,
                    s.name as service_name, s.category_id, c.name as category_name
             FROM orders o
             JOIN services s ON o.service_id = s.id
             JOIN service_categories c ON s.category_id = c.id
             WHERE o.status IN (4, 5)
        """
        
        if start_date:
            orders_query += f" AND o.created_at >= '{start_date}'"
        if end_date:
            orders_query += f" AND o.created_at <= '{end_date}'"
        
        orders_query += ") orders_data"
        
        orders_df = self.spark.read.jdbc(
            url=jdbc_url,
            table=orders_query,
            properties=connection_properties
        )
        
        return orders_df
    
    def load_user_info(self):
        """加载用户信息"""
        jdbc_url = f"jdbc:mysql://{os.getenv('MYSQL_HOST')}:{os.getenv('MYSQL_PORT')}/elderly_care_db"
        connection_properties = {
            "user": os.getenv('MYSQL_USER'),
            "password": os.getenv('MYSQL_PASSWORD'),
            "driver": "com.mysql.cj.jdbc.Driver"
        }
        
        users_df = self.spark.read.jdbc(
            url=jdbc_url,
            table="(SELECT id, gender, age, created_at FROM users WHERE status=1) users_data",
            properties=connection_properties
        )
        
        return users_df
    
    def load_service_views(self):
        """从Redis加载服务浏览数据"""
        # 获取所有服务的浏览次数
        view_keys = self.redis_client.keys('service:views:*')
        view_data = []
        
        for key in view_keys:
            service_id = key.split(':')[-1]
            views = int(self.redis_client.get(key) or 0)
            view_data.append((int(service_id), views))
        
        schema = StructType([
            StructField("service_id", IntegerType(), True),
            StructField("views", IntegerType(), True)
        ])
        
        return self.spark.createDataFrame(view_data, schema)
    
    def calculate_user_features(self, orders_df):
        """计算用户特征"""
        # 用户消费特征
        user_features = orders_df.groupBy("user_id").agg(
            count("id").alias("order_count"),
            sum("total_amount").alias("total_spent"),
            avg("total_amount").alias("avg_order_amount"),
            max("total_amount").alias("max_order_amount"),
            min("total_amount").alias("min_order_amount"),
            count(when(col("status") == 5, True)).alias("review_count")
        )
        
        # 用户偏好服务类别
        category_pref = orders_df.groupBy("user_id", "category_id", "category_name").agg(
            count("id").alias("category_count")
        )
        
        # 找出每个用户最喜欢的类别
        window_spec = Window.partitionBy("user_id").orderBy(col("category_count").desc())
        top_category = category_pref.withColumn("rank", row_number().over(window_spec)) \
            .filter(col("rank") == 1) \
            .select("user_id", "category_id", "category_name")
        
        # 合并特征
        user_features = user_features.join(top_category, "user_id", "left")
        
        # 计算用户活跃度分数
        user_features = user_features.withColumn(
            "activity_score",
            when(col("order_count") >= 10, 5)
            .when(col("order_count") >= 5, 4)
            .when(col("order_count") >= 3, 3)
            .when(col("order_count") >= 1, 2)
            .otherwise(1)
        )
        
        # 计算用户价值分段
        user_features = user_features.withColumn(
            "value_level",
            when(col("total_spent") >= 5000, "高价值")
            .when(col("total_spent") >= 2000, "中高价值")
            .when(col("total_spent") >= 500, "中等价值")
            .when(col("total_spent") >= 100, "低价值")
            .otherwise("潜在用户")
        )
        
        return user_features
    
    def calculate_service_features(self, orders_df, views_df):
        """计算服务特征"""
        # 服务订单统计
        service_stats = orders_df.groupBy("service_id", "service_name", "category_id", "category_name").agg(
            count("id").alias("order_count"),
            sum("total_amount").alias("total_revenue"),
            avg("total_amount").alias("avg_price"),
            count("user_id").alias("unique_users")
        )
        
        # 合并浏览次数
        if views_df:
            service_stats = service_stats.join(views_df, "service_id", "left")
            service_stats = service_stats.fillna({"views": 0})
        else:
            service_stats = service_stats.withColumn("views", lit(0))
        
        # 计算热度分数
        service_stats = service_stats.withColumn(
            "popularity_score",
            col("order_count") * 10 + col("views") * 0.1
        )
        
        # 热度排名
        window_spec = Window.orderBy(col("popularity_score").desc())
        service_stats = service_stats.withColumn("popularity_rank", row_number().over(window_spec))
        
        return service_stats
    
    def build_recommendation_model(self, orders_df):
        """构建协同过滤推荐模型"""
        # 准备ALS训练数据
        # 将订单数量作为隐式反馈的强度
        als_data = orders_df.groupBy("user_id", "service_id").agg(
            count("id").alias("interaction_count")
        )
        
        # 将interaction_count映射到1-5的评分范围
        als_data = als_data.withColumn(
            "rating",
            when(col("interaction_count") >= 5, 5.0)
            .when(col("interaction_count") >= 3, 4.0)
            .when(col("interaction_count") >= 2, 3.0)
            .otherwise(2.0)
        )
        
        # 分割训练集和测试集
        train_data, test_data = als_data.randomSplit([0.8, 0.2], seed=42)
        
        # 训练ALS模型
        als = ALS(
            maxIter=10,
            regParam=0.1,
            userCol="user_id",
            itemCol="service_id",
            ratingCol="rating",
            coldStartStrategy="drop",
            nonnegative=True
        )
        
        model = als.fit(train_data)
        
        # 评估模型
        predictions = model.transform(test_data)
        evaluator = RegressionEvaluator(
            metricName="rmse",
            labelCol="rating",
            predictionCol="prediction"
        )
        rmse = evaluator.evaluate(predictions)
        print(f"ALS Model RMSE: {rmse}")
        
        return model
    
    def generate_recommendations(self, model, user_features, service_features, top_n=10):
        """生成个性化推荐"""
        # 获取所有用户和服务
        users = user_features.select("user_id")
        services = service_features.select("service_id")
        
        # 使用ALS模型生成推荐
        user_recs = model.recommendForUserSubset(users, top_n * 2)
        
        # 解析推荐结果
        recs_exploded = user_recs.select(
            "user_id",
            explode("recommendations").alias("rec")
        ).select(
            "user_id",
            col("rec.service_id").alias("service_id"),
            col("rec.rating").alias("predicted_rating")
        )
        
        # 关联服务特征
        recs_with_features = recs_exploded.join(
            service_features.select("service_id", "service_name", "category_name", "popularity_rank"),
            "service_id"
        )
        
        # 综合排序：预测评分 * 0.7 + 热度排名归一化 * 0.3
        max_rank = service_features.agg(max("popularity_rank")).collect()[0][0]
        
        recs_with_features = recs_with_features.withColumn(
            "final_score",
            col("predicted_rating") * 0.7 + 
            (1 - col("popularity_rank") / lit(max_rank)) * 0.3
        )
        
        # 为每个用户取Top N
        window_spec = Window.partitionBy("user_id").orderBy(col("final_score").desc())
        final_recs = recs_with_features.withColumn("rank", row_number().over(window_spec)) \
            .filter(col("rank") <= top_n) \
            .drop("rank")
        
        return final_recs
    
    def user_segmentation(self, user_features):
        """用户分群 - KMeans聚类"""
        # 准备聚类特征
        feature_cols = ["order_count", "total_spent", "avg_order_amount"]
        
        # 处理空值
        for col_name in feature_cols:
            user_features = user_features.fillna({col_name: 0})
        
        # 特征向量化
        assembler = VectorAssembler(
            inputCols=feature_cols,
            outputCol="features"
        )
        user_vectors = assembler.transform(user_features)
        
        # 标准化
        scaler = StandardScaler(
            inputCol="features",
            outputCol="scaled_features",
            withStd=True,
            withMean=True
        )
        scaler_model = scaler.fit(user_vectors)
        user_scaled = scaler_model.transform(user_vectors)
        
        # KMeans聚类
        kmeans = KMeans(
            k=5,
            seed=42,
            featuresCol="scaled_features",
            predictionCol="cluster"
        )
        model = kmeans.fit(user_scaled)
        user_clusters = model.transform(user_scaled)
        
        # 分析聚类特征
        cluster_stats = user_clusters.groupBy("cluster").agg(
            count("user_id").alias("user_count"),
            avg("order_count").alias("avg_orders"),
            avg("total_spent").alias("avg_spent"),
            avg("avg_order_amount").alias("avg_order")
        ).orderBy("cluster")
        
        # 定义聚类标签
        cluster_labels = {
            0: "新用户",
            1: "活跃用户",
            2: "高价值用户",
            3: "流失风险用户",
            4: "沉睡用户"
        }
        
        user_clusters = user_clusters.withColumn(
            "segment",
            when(col("cluster") == 0, "新用户")
            .when(col("cluster") == 1, "活跃用户")
            .when(col("cluster") == 2, "高价值用户")
            .when(col("cluster") == 3, "流失风险用户")
            .otherwise("沉睡用户")
        )
        
        return user_clusters, cluster_stats
    
    def analyze_temporal_patterns(self, orders_df):
        """分析时间模式"""
        # 添加时间特征
        orders_with_time = orders_df.withColumn(
            "hour", hour("created_at")
        ).withColumn(
            "day_of_week", dayofweek("created_at")
        ).withColumn(
            "month", month("created_at")
        ).withColumn(
            "year", year("created_at")
        )
        
        # 按小时统计订单量
        hourly_stats = orders_with_time.groupBy("hour").agg(
            count("id").alias("order_count"),
            avg("total_amount").alias("avg_amount")
        ).orderBy("hour")
        
        # 按星期统计
        weekly_stats = orders_with_time.groupBy("day_of_week").agg(
            count("id").alias("order_count"),
            sum("total_amount").alias("total_revenue")
        ).orderBy("day_of_week")
        
        # 按月份统计趋势
        monthly_trend = orders_with_time.groupBy("year", "month").agg(
            count("id").alias("order_count"),
            sum("total_amount").alias("total_revenue"),
            count("user_id").alias("unique_users")
        ).orderBy("year", "month")
        
        return {
            "hourly_stats": hourly_stats,
            "weekly_stats": weekly_stats,
            "monthly_trend": monthly_trend
        }
    
    def save_analysis_results(self, user_features, service_features, recommendations, clusters):
        """保存分析结果到MySQL和Redis"""
        jdbc_url = f"jdbc:mysql://{os.getenv('MYSQL_HOST')}:{os.getenv('MYSQL_PORT')}/elderly_care_db"
        connection_properties = {
            "user": os.getenv('MYSQL_USER'),
            "password": os.getenv('MYSQL_PASSWORD'),
            "driver": "com.mysql.cj.jdbc.Driver"
        }
        
        # 保存用户特征到MySQL
        user_features.select(
            "user_id", "order_count", "total_spent", "avg_order_amount",
            "activity_score", "value_level", "category_id", "category_name"
        ).write.jdbc(
            url=jdbc_url,
            table="user_features",
            mode="overwrite",
            properties=connection_properties
        )
        
        # 保存服务特征
        service_features.select(
            "service_id", "order_count", "total_revenue", "unique_users",
            "views", "popularity_score", "popularity_rank"
        ).write.jdbc(
            url=jdbc_url,
            table="service_features",
            mode="overwrite",
            properties=connection_properties
        )
        
        # 保存用户分群结果
        clusters.select("user_id", "cluster", "segment").write.jdbc(
            url=jdbc_url,
            table="user_segments",
            mode="overwrite",
            properties=connection_properties
        )
        
        # 将推荐结果缓存到Redis（24小时有效）
        recs_pdf = recommendations.toPandas()
        for user_id, group in recs_pdf.groupby("user_id"):
            rec_list = group[["service_id", "service_name", "final_score"]].to_dict("records")
            self.redis_client.setex(
                f"recommendations:user:{user_id}",
                86400,  # 24小时
                json.dumps(rec_list)
            )
        
        print("Analysis results saved successfully")
    
    def run_daily_analysis(self):
        """执行每日分析任务"""
        print(f"Starting daily analysis at {datetime.now()}")
        
        # 加载数据（分析最近90天的数据）
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=90)
        
        print("Loading data...")
        orders_df = self.load_user_orders(
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat()
        )
        users_df = self.load_user_info()
        views_df = self.load_service_views()
        
        # 缓存订单数据
        orders_df.cache()
        
        print("Calculating user features...")
        user_features = self.calculate_user_features(orders_df)
        
        print("Calculating service features...")
        service_features = self.calculate_service_features(orders_df, views_df)
        
        print("Building recommendation model...")
        rec_model = self.build_recommendation_model(orders_df)
        
        print("Generating recommendations...")
        recommendations = self.generate_recommendations(
            rec_model, user_features, service_features, top_n=20
        )
        
        print("Performing user segmentation...")
        user_clusters, cluster_stats = self.user_segmentation(user_features)
        
        print("Analyzing temporal patterns...")
        temporal_patterns = self.analyze_temporal_patterns(orders_df)
        
        print("Saving results...")
        self.save_analysis_results(
            user_features, service_features, 
            recommendations, user_clusters
        )
        
        # 输出统计信息
        print("\n=== Analysis Summary ===")
        print(f"Total users analyzed: {user_features.count()}")
        print(f"Total services analyzed: {service_features.count()}")
        print(f"Total orders analyzed: {orders_df.count()}")
        
        print("\nCluster Statistics:")
        cluster_stats.show()
        
        print("\nHourly Order Distribution:")
        temporal_patterns["hourly_stats"].show()
        
        # 清理缓存
        orders_df.unpersist()
        
        print(f"\nAnalysis completed at {datetime.now()}")
        
        return {
            "user_features": user_features,
            "service_features": service_features,
            "recommendations": recommendations,
            "clusters": user_clusters,
            "temporal_patterns": temporal_patterns
        }


class RealTimeAnalytics:
    """实时分析类 - 使用Spark Streaming"""
    
    def __init__(self, spark_session):
        self.spark = spark_session
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', ''),
            decode_responses=True
        )
    
    def process_streaming_orders(self):
        """处理实时订单流"""
        # 从Kafka读取订单数据
        orders_stream = self.spark \
            .readStream \
            .format("kafka") \
            .option("kafka.bootstrap.servers", os.getenv('KAFKA_SERVERS', 'localhost:9092')) \
            .option("subscribe", "orders") \
            .option("startingOffsets", "latest") \
            .load()
        
        # 解析JSON数据
        schema = StructType([
            StructField("order_id", IntegerType()),
            StructField("user_id", IntegerType()),
            StructField("service_id", IntegerType()),
            StructField("amount", DoubleType()),
            StructField("timestamp", TimestampType())
        ])
        
        parsed_orders = orders_stream.select(
            from_json(col("value").cast("string"), schema).alias("data")
        ).select("data.*")
        
        # 添加水印和窗口聚合
        windowed_stats = parsed_orders \
            .withWatermark("timestamp", "10 minutes") \
            .groupBy(
                window("timestamp", "5 minutes"),
                "service_id"
            ) \
            .agg(
                count("*").alias("order_count"),
                sum("amount").alias("total_amount")
            )
        
        # 输出到Redis
        def write_to_redis(df, epoch_id):
            rows = df.collect()
            for row in rows:
                service_id = row.service_id
                stats = {
                    "window_start": str(row.window.start),
                    "window_end": str(row.window.end),
                    "order_count": row.order_count,
                    "total_amount": float(row.total_amount or 0)
                }
                self.redis_client.setex(
                    f"realtime:service:{service_id}",
                    600,  # 10分钟
                    json.dumps(stats)
                )
        
        query = windowed_stats \
            .writeStream \
            .foreachBatch(write_to_redis) \
            .outputMode("update") \
            .trigger(processingTime="1 minute") \
            .start()
        
        return query


def main():
    """主函数"""
    # 创建Spark会话
    spark = SparkSession.builder \
        .appName("ElderlyCare-Analytics") \
        .config("spark.sql.adaptive.enabled", "true") \
        .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
        .getOrCreate()
    
    try:
        # 执行批量分析
        analyzer = UserBehaviorAnalysis(spark)
        results = analyzer.run_daily_analysis()
        
        # 可选：启动实时分析
        # realtime = RealTimeAnalytics(spark)
        # query = realtime.process_streaming_orders()
        # query.awaitTermination()
        
    except Exception as e:
        print(f"Error in analysis: {e}")
        raise
    finally:
        spark.stop()


if __name__ == "__main__":
    main()