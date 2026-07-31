FROM apache/airflow:3.2.2-python3.11

USER root

ARG TARGETARCH

# Headless JRE - required to run PySpark in local[*] mode inside the Airflow task process.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-${TARGETARCH}
ENV PATH=$JAVA_HOME/bin:$PATH

USER airflow

RUN pip install --no-cache-dir pyspark==3.5.5

# Pre-resolve into the image so tasks don't hit Maven at runtime. Containers run
# with an arbitrary UID (see docker-compose.yaml's `user: ${AIRFLOW_UID}:0`), not
# necessarily this "airflow" build-time user, so the cache must be group-writable
# for GID 0. Keep the package list in sync with core/utils/spark/session.py's _PACKAGES.
RUN python -c "from pyspark.sql import SparkSession; \
SparkSession.builder.master('local[1]').config('spark.jars.packages', \
'org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.8.1,org.apache.iceberg:iceberg-aws-bundle:1.8.1,org.postgresql:postgresql:42.7.4' \
).getOrCreate().stop()" \
    && chmod -R g+rwX /home/airflow/.ivy2
