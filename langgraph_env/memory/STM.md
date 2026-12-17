# Short-term memory (STM)

We use STM in conversational AI to keep track of multiple exchanges in one
conversation.

**Example:** if we go to a hotel, we get a token. We need to remember the token
number until we receive the food item. Then our brain drops that token number,
because there is no use remembering it.

We use the same idea with our LLM. The context of the conversation is used only
in that session. A new session does not see it.

**Note:** the model does not remember by itself. The app sends the earlier
messages to it. Old messages are deleted only if we do not save them; with a
database (like `MongoDBSaver`) they stay saved under the `thread_id`.

This is called STM: short-term memory.
