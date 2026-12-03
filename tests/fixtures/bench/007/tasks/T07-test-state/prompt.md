# Cache evicts the key that was just read

The cache test shows the wrong key being evicted after a read. A successful
`get` should count as a use, and updating an existing key should also make it
the most recently used entry. Separate cache instances must not share state.
