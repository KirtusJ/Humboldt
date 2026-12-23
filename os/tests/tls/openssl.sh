# more servers, by OpenSSL itself: 9013 AES only, 9014 P-256 only, 9015 both, 9016 AES-256 only (must be refused), 9017 P-384 only (refused), 9018 changes its keys while talking
cd $1
run() { p=$1; shift; openssl s_server -accept 127.0.0.1:$p -cert 1.pem -cert_chain 1.pem -key 1.pem -tls1_3 -www "$@" > s$p.log 2>&1 & echo $! >> pids; }
: > pids  # to stop them: kill $(cat pids)
run 9013 -ciphersuites TLS_AES_128_GCM_SHA256
run 9014 -groups P-256
run 9015 -ciphersuites TLS_AES_128_GCM_SHA256 -groups P-256
run 9016 -ciphersuites TLS_AES_256_GCM_SHA384
run 9017 -groups P-384
