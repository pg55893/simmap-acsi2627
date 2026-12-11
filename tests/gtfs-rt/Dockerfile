# Validação dos feeds GTFS-RT com o validador oficial do MobilityData (issue #9).
# O validador não tem JAR público sem autenticação: compila-se aqui a partir de um commit fixo.
ARG VALIDADOR_COMMIT=7041fa3fcaf674bf730e17325c179d329cdff6f2

FROM maven:3.9-eclipse-temurin-17 AS validador
ARG VALIDADOR_COMMIT
ADD https://github.com/MobilityData/gtfs-realtime-validator/archive/${VALIDADOR_COMMIT}.tar.gz /tmp/validador.tar.gz
RUN mkdir /src && tar xzf /tmp/validador.tar.gz -C /src --strip-components=1 \
 && mvn -B -q -f /src/gtfs-realtime-validator-lib/pom.xml package -DskipTests \
 && cp /src/gtfs-realtime-validator-lib/target/*-withAllDependencies.jar /validador.jar

FROM python:3.12-slim
ARG VALIDADOR_COMMIT
COPY --from=eclipse-temurin:17-jre /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH=/opt/java/openjdk/bin:$PATH VALIDADOR_COMMIT=${VALIDADOR_COMMIT}
WORKDIR /validacao
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=validador /validador.jar /validador/validador.jar
COPY resumo.py validar.py ./
ENTRYPOINT ["python", "validar.py"]
