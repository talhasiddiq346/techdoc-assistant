const express = require('express');
const app = express();
const PORT = process.env.PORT || 3000;

app.get('/users', (req, res) => res.json([]));
app.post('/users', (req, res) => res.status(201).json({}));
app.delete('/users/:id', (req, res) => res.sendStatus(204));

export async function fetchUser(id, opts) { return null; }
const hashPassword = (pw, rounds = 10) => pw;
app.listen(PORT);
