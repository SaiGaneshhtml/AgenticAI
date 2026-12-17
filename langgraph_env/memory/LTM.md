# Long-term memory (LTM)

We use this type of memory to remember the user in the long term.

Like in the previous example, we have a food order. We have "Ganesh" and a token
number. We need to store the user name in LTM, because when the user comes to the
app again, we need to remember the user name and ask something like "Hey Ganesh,
what's your order?"

We could store this kind of data as our whole app conversation, like the initial
conversation. But here is the issue: if we store it like this in LTM, it causes a
context window problem, and we also do not know which data we need to store in
LTM.

To organise it, there are 3 types:

- Factual memory
- Episodic memory
- Semantic memory

---

## Corrections and notes

**Right:** long-term memory remembers the user when they come back. Saving the
whole conversation fills the context window, so we must choose what to save.

**Fix:** the three types do not solve the context window problem by themselves.
They only help us sort the information. The solution is:

1. **Pick** only the useful information from the chat.
2. **Save** it (in LangGraph, a **Store**), under the user's ID.
3. **Fetch** only what is needed for the new question.
4. **Add** it to the prompt.

The whole chat is not sent to the model again.

**Hotel example**

| Information | Memory | Why |
|---|---|---|
| Token number | short-term | needed only until the food arrives |
| Name is Ganesh | long-term, factual | needed on the next visit |
| Ordered dosa last Sunday | long-term, episodic | something that happened |
| Dosa is made from rice and lentil batter | long-term, semantic | general knowledge |

On the next visit: "Hey Ganesh, would you like dosa again?"
It should not ask for the old token number.
