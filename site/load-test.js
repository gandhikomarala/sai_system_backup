const autocannon = require('autocannon');

const url = process.env.TEST_URL || 'http://localhost:3000/api/dashboard';

const instance = autocannon({
  url: url,
  connections: 1000,
  pipelining: 1,
  duration: 10,
  headers: {
    // You can provide a valid auth token if the route is protected
    'Authorization': 'Bearer YOUR_TEST_TOKEN_HERE' 
  }
}, console.log);

autocannon.track(instance, { renderProgressBar: true });

instance.on('done', (result) => {
  console.log('Load test completed.');
  console.log('Latency Avg:', result.latency.average, 'ms');
  console.log('Req/Sec:', result.requests.average);
  console.log('Total Requests:', result.requests.total);
  console.log('Total Errors:', result.errors);
});
