const fastify = require('fastify')({ logger: false });
const { verifyContainerSpec } = require('./verifier');

fastify.post('/admission/verify', async (request, reply) => {
  const body = request.body;
  if (!body || !body.container_spec || !body.request_id) {
    return reply.status(400).send({
      status: 'REJECTED',
      reason: 'MISSING_SPEC',
      request_id: body ? body.request_id || null : null
    });
  }

  const result = verifyContainerSpec(body.container_spec, { request_id: body.request_id });

  if (result.status === 'ACCEPTED') {
    return reply.status(200).send(result);
  } else {
    return reply.status(422).send(result);
  }
});

const start = async () => {
  try {
    await fastify.listen({ port: 3000, host: '0.0.0.0' });
  } catch (err) {
    process.exit(1);
  }
};

start();
