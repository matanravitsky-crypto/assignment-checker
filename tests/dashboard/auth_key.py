"""A throwaway RSA key for the sign-in tests, and one token signed with it by OpenSSL.

The key was made for these tests only (`openssl genrsa 2048`) and protects nothing: the tests use it to play Google.
OPENSSL_TOKEN was signed by `openssl dgst -sha256 -sign`, so the signature check in dashboard/auth.py is tested
against an implementation that is not its own. Its claims: admin@post.bgu.ac.il, aud test-client..., iat 1800000000,
exp 1800003600.
"""
KID = "openssl-key"
E = 65537
N = int(
    "df00a7dd6cb7dfc1b5a83850dc48e783bbd27611a7defe783d868bdf926dba107c83ee97b45ba9a3aae6114f245f2fa6b9c1"
    "9bedaf072c6a996c280916e431090f5a6ee38618b6be1835a430f7c13e2881644bb79aa7024c71312fe405ee0470687f115a"
    "9eedb0bd38e390ef0552becf39b1d867918cd962585e795005258e310e2e2df0233ebf7ac90a20739bcf0b34e8721c24c1bf"
    "9d19129a623857572be7cdd45b81373d0e9c9d86b0b73948fe2343c0243eaea596c41f2357981c227dbaf2605a37d331b9db"
    "d7311508da35b3df152525b6eed9a1b9163003c8e1f19cbc56a45f8efd9f1c1c0328aef554f1c7335df0bd0fa53794404dd5"
    "886d14182045", 16)
D = int(
    "4301f2eedd66a8e50f7d3322d4f6511eabd6d3247e014b0c7d4c4b064c7d0d1e3c13f6a2fe0e56fc7773373b452e16e6edc5"
    "27e1f5285e27cfdf086ea6c2bd9b3fd24824b4dc03393e940bb8ad1193685f6cf03584d26f25e2134a1525d4fddf7afec78b"
    "a7dabb33387f64c2f5a205f4c59cd36e57756fb295e41966ba8d2cdaaffe44dde5a0e491f46a03828cda7889b5d1bf6df8d2"
    "a79b5fcc4e9e42df6f8acda7bbd845eb2dcf2d0ea9e7e7c3bd1e9a82831adc0417c5e93c48b0b6875d470dc26699c054b6b7"
    "2748914babc7fac5c3c67a9f7ccfbae6a8e569e20d6962ecdad903a6bb9013759ededbfc646227e56c9dfda89eb7dbe0a157"
    "a4f7bf3c9ab7", 16)
OPENSSL_TOKEN = (
    "eyJhbGciOiAiUlMyNTYiLCAia2lkIjogIm9wZW5zc2wta2V5IiwgInR5cCI6ICJKV1QifQ.eyJpc3MiOiAiaHR0cHM6Ly9hY2Nvd"
    "W50cy5nb29nbGUuY29tIiwgImF1ZCI6ICJ0ZXN0LWNsaWVudC5hcHBzLmdvb2dsZXVzZXJjb250ZW50LmNvbSIsICJzdWIiOiAiM"
    "TAwMDAwMSIsICJlbWFpbCI6ICJhZG1pbkBwb3N0LmJndS5hYy5pbCIsICJlbWFpbF92ZXJpZmllZCI6IHRydWUsICJoZCI6ICJwb"
    "3N0LmJndS5hYy5pbCIsICJuYW1lIjogIlRlc3QgQWRtaW4iLCAiaWF0IjogMTgwMDAwMDAwMCwgImV4cCI6IDE4MDAwMDM2MDB9."
    "NVcj6j8fqGhEvXF6Er3zgm_TCg3BdJfZwiLHp7PFzZJuQ7ohbfolFlng0x1OMxjC7QzOFg9txPKefzpeMWogKRTe7XrjCeyozC2m"
    "-QpcC36cd91_QE3aE4_zAKwSCmXcT1aFkZZ3RZfV_NOdsdEi1dYUGXlcUUI7qcR6EZkd-H2iR_3ILKcDeX-aD3WWTm-m8D_1b-"
    "ua59MjvdeCb-0Udt1o4edTPnO7vk8r-3b_94nXXjDsgWX7oK5S1JjRZTfDpY-"
    "1bWdR1rhjp_KFs8LCJxqcKY7XUODV68EavIrPTY4Pp7lWa9LgjkLJHuzVri_Z5eMVerVgeZgNPbZDhdLRlw")
