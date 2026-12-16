Start the server, then call the endpoints:

```bash
curl http://localhost:3000/users
curl -X POST http://localhost:3000/users
curl -X DELETE http://localhost:3000/users/42
```

The default port is not specified in the facts; set `PORT` explicitly.
