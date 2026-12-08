# Spring Boot 3 / Java 21 银行服务。多阶段构建：Maven 编译 -> JRE Alpine 运行。
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml .
# 先单独拉依赖，源码改动时可复用这一层缓存
RUN mvn -B -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre-alpine AS runtime
RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --from=build /build/target/*.jar /app/app.jar
# 容器内必须监听 0.0.0.0；application.properties 默认绑 127.0.0.1 只适合本机
ENV SERVER_ADDRESS=0.0.0.0 \
    JAVA_OPTS="-XX:MaxRAMPercentage=75 -XX:+UseSerialGC" \
    TZ=Asia/Shanghai
USER app
EXPOSE 8080
ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
