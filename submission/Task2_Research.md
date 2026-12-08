# Practical Task 2 – Research Answers

## 1. The Python `requests` module

`requests` is a third-party Python library (installed with `pip install requests`) that makes
talking to web servers over HTTP simple. Python's built-in tools for this (`urllib`) are quite
low-level, so `requests` wraps the details – building URLs, encoding data, handling headers,
cookies and connections – behind a short, readable interface.

You use it by calling a function named after the HTTP method you want, passing the URL:

```python
import requests

r = requests.get("https://api.example.com/items", params={"page": 2}, timeout=10)
r.status_code        # e.g. 200
r.json()             # response body parsed from JSON into Python dicts/lists

requests.post("https://api.example.com/items", json={"name": "Mug"}, headers={"Authorization": "Bearer ..."})
```

`get`, `post`, `put`, `patch` and `delete` each send that kind of request and return a `Response`
object. That object gives you the status code, headers, the raw text (`.text`) or bytes
(`.content`), and `.json()` to decode JSON. Query-string values go in `params`, form data in
`data`, JSON bodies in `json`, and custom headers in `headers`. `Session` objects reuse a connection
and keep cookies between calls, and `raise_for_status()` turns 4xx/5xx replies into exceptions so
errors are not silently ignored. It is also good practice to set a `timeout`.

## 2. JSON and XML

Both are text formats for storing and exchanging structured data between programs, for example
between a web server and a browser or between two services.

**JSON** (JavaScript Object Notation) represents data as key/value objects `{}`, arrays `[]`,
strings, numbers, booleans and null. It is the usual format for web APIs, configuration files
and data sent from a front end to a back end.

**XML** (eXtensible Markup Language) represents data as a tree of named tags with optional
attributes. It is common in older enterprise/SOAP web services, office document formats, RSS/Atom
feeds, sitemaps and Android layouts/configuration files.

### JSON
**Advantages**
1. Compact and light, so it is quick to send and store.
2. Easy for people to read and write.
3. Maps directly onto the data structures of most languages (dictionaries/lists), and parsing is
   built in to Python and JavaScript.
4. Fast to parse and widely supported, making it the default for modern REST APIs.

**Disadvantages**
1. No comments allowed, which makes config files harder to document.
2. Few data types: no native date type, no distinction between integers and floats, so these must
   be agreed by convention.
3. No built-in schema or validation (an extra standard such as JSON Schema is needed).
4. Less suited to document-style content with mixed text and markup, and a single syntax error
   (like a trailing comma) makes the whole file invalid.

### XML
**Advantages**
1. Very flexible – you define your own tags and can nest structures as deeply as needed.
2. Strong validation using DTD or XSD schemas, so the structure can be strictly enforced.
3. Supports attributes, namespaces and comments, and handles mixed content (text with markup)
   well, so it suits documents.
4. Mature tooling such as XPath and XSLT for searching and transforming data.

**Disadvantages**
1. Verbose – every value needs opening and closing tags, so files are larger and slower to transfer.
2. Harder for humans to read and write than JSON.
3. Parsing is heavier and more complex, and does not map cleanly onto native programming types.
4. Misconfigured parsers can be vulnerable to attacks such as XXE (external entity injection).

## 3. RESTful APIs

An **API** lets one program use the features or data of another. **REST** (Representational State
Transfer) is a style for designing web APIs on top of HTTP. A RESTful API exposes **resources**
(things like users, products or orders), each with its own URL, such as `/products/5`.

**How it works:** the client sends an HTTP request and the server replies with a status code and
usually a JSON representation of the resource. The HTTP method says what to do:
`GET` reads, `POST` creates, `PUT`/`PATCH` update, and `DELETE` removes. For example,
`GET /products/5` returns product 5 and `DELETE /products/5` removes it. A key rule is that REST is
**stateless**: every request must carry everything the server needs (e.g. an auth token), because
the server does not remember earlier requests.

**Used for:** letting web and mobile front ends talk to back ends, connecting separate services
(microservices), and giving third parties access to a platform's data (payments, maps, weather,
social media, etc.).

**Advantages**
1. Simple and built on standard HTTP, so it is easy to learn and works with almost any language.
2. Stateless design makes it easy to scale across many servers.
3. Client and server are separate, so each can change independently (e.g. a website and a mobile
   app can use the same API).
4. Cacheable responses and flexible formats (usually JSON) improve performance and compatibility.

**Disadvantages**
1. Over-fetching or under-fetching: endpoints return fixed shapes, so clients may get more data than
   they need or must make several requests to collect what they want.
2. Being stateless means authentication data is sent with every request, adding overhead.
3. No strict standard – design, naming, versioning and error handling vary between APIs, and
   changing an API can break existing clients.
4. Not ideal for real-time features (live chat, streaming), which suit WebSockets better, and
   security (authentication, rate limiting, input validation) must be added by the developer.
