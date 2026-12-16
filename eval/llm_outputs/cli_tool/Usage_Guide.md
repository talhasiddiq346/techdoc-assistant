Run from the command line:

```bash
python main.py https://example.com/file.zip --dest ./downloads --retries 3
```

Or call the function from Python:

```python
path = download("https://example.com/file.zip", dest=".")
```

Behaviour of `--retries` beyond being accepted is not specified in the source.
