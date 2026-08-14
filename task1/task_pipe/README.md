# Implement Bounded Fan-Out Endpoint with Maven Property Tests

## Overview
This task evaluates AI coding agents on building a bounded-concurrency HTTP fan-out endpoint in Python while verifying its correctness using a Java Maven property-testing harness.

## Architecture
- `/app/gateway.py`: Python HTTP server managing shard lookups and `/v2/fanout`.
- `/app/shard_backend.py`: Simulated shard backend HTTP services.
- `/app/pom.xml`: Maven configuration for Java property tests.
- `/app/src/test/java/com/shardgateway/FanoutPropertyTest.java`: Java property test harness generating random nested JSON trees.

## Verification
The verifier runs in a separate container and executes `python3 -m pytest` which triggers `mvn test` in `/app`.
