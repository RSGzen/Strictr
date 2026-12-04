# Profiles without a nickname fail

`display_name` works when a person has a nickname, but profiles without one
break at runtime. mypy reports that the optional nickname is passed to a
function that requires a string. A missing or blank nickname should fall back
to the given name.
