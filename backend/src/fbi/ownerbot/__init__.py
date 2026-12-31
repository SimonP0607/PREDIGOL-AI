"""«PrediGol avisos», the owner's bot, where it needs the whole of PrediGol (UX-603): the picks of the day and why there were none, his parlays, what the AI costs, the
long reports, and what the bot answers when he asks.

THE WORKER'S ALONE. ``fbi.notify`` writes and sends the messages, and the messenger, the API and the readers' AI load it too: none of them may reach PrediGol
Intelligence. What does reach it lives here, and the worker hands it to the notifier (``fbi.ownerbot.hands``). No package of ``fbi`` imports this one
(tests/unit/test_user_layer_isolation.py)."""
