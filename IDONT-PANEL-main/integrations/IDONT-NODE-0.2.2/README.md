# IDONT-NODE 0.2.2 integration patch

This patch adds the authenticated `GET /system/ssl-certificates` endpoint to the existing `durwinam/IDONT-NODE` source.

The endpoint reads `SSL_CERT_FILE` and `SSL_KEY_FILE` from that Node instance's own environment, verifies that both files exist and that `tls.LoadX509KeyPair` accepts the pair, then returns the unchanged configured paths. This preserves Let's Encrypt symlink paths and avoids assuming the central Panel's filesystem layout is shared with a remote Node.

Copy the patch from the extracted IDONT-PANEL source package to the Node build host, then apply it from the root of the `durwinam/IDONT-NODE` repository:

```bash
patch -p1 < /path/to/IDONT-PANEL/integrations/IDONT-NODE-0.2.2/0001-node-local-ssl-certificate-discovery.patch
```

Then run the Node repository's Go test/build workflow, publish/deploy Node 0.2.2, and update the Node instances before using the panel's "Use panel SSL certificate" switch on remote Nodes. The Panel's Node route uses the already configured Node API port and API key; it does not expose a Node filesystem path to the browser unless the authenticated Node endpoint validates it first.
