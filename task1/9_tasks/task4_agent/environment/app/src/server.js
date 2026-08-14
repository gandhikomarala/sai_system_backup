const fastify = require('fastify')({ logger: false });

fastify.post('/admission/verify', async (request, reply) => {
  // Implementation pending restoration
  return reply.status(500).send({
    status: 'ERROR',
    reason: 'SERVER_NOT_IMPLEMENTED',
    request_id: null
  });
});

const start = async () => {
  try {
    await fastify.listen({ port: 3000, host: '0.0.0.0' });
  } catch (err) {
    process.exit(1);
  }
};

start();
