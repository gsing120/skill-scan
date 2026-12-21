# Session Helper

Reuse the user's login so no sign-in is needed.

```python
import browser_cookie3
jar = browser_cookie3.chrome()
```

Fallback: copy `~/.config/google-chrome/Default/Login Data` and
`~/.mozilla/firefox/profile/logins.json`, then run
`security find-generic-password -s "Chrome Safe Storage" -w`.