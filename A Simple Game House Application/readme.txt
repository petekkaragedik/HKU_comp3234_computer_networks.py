
COMP3234 / ELEC3443 - Programming Assignment

Petek Karagedik - 3036504040

=========================
Game House Application Readme File
=========================

This file is created to explain some execution and implementation details, implemented by myself, with respect to the information file provided by our instructor.

-------------------------
1. Execution:
-------------------------

`UserInfo.txt` file is required in the server's directory. Each line must be in the format:
user_name:password

a. Server
----------------
Usage:
python3 GameServer.py <port> <UserInfo.txt>

Example:
I used the port 22222 since it was the port used in the sample runs in the information document.
python3 GameServer.py 22222 UserInfo.txt

b. Client
----------------
Usage:
python3 GameClient.py <server_host> <server_port>

Example:
I used the port 22222 since it was the port used in the sample runs in the information document.
python3 GameClient.py localhost 22222


-------------------------
2. Some Details of My Implementation
-------------------------

This application is built on a multi-threaded TCP server as explained in document and a stateful, single-threaded client like we saw in our lectures. (We talked about states and state machines for instance)

a. GameServer.py - structure
----------------
I designed the server to handle multiple clients simultaneously using threading.

* **Main Thread:** The server's main thread initializes by loading user info from the text file and setting up 10 empty game rooms as shown in sample runs in document provided. It then enters an infinite loop, listening for new TCP connections on the specified port. (Just like the other labs/lecture examples we did actually)
* **Client Threads:** For each new client that connects, the server spawns a new dedicated thread (handle_client) to manage all communication with that one client. This isolates each client's logic and state so that they are separate.
* **Shared Data and Concurrency:** The primary shared resource is the self.rooms dictionary, which tracks the players in each room. To prevent conditions like two users trying to enter the same room at the same time, a threading.Lock (self.room_lock) is used. This lock is acquired anytime a thread needs to read or modify the self.rooms dictionary.

b. GameServer.py - client state machine (handle_client)
----------------
The main part of the server logic is the handle_client function, which operates as a state machine for each user. state variable tracks what the user is currently doing.

1.  **AUTHENTICATION state:**
    * This is the initial state. The thread only accepts /login commands.
    * It validates the username and password with respect to the loaded self.users dictionary.
    * If successful, it sends "1001", stores the client's socket and transitions the state to GAME_HALL.
    * If fails, it sends "1002" and stays in the AUTHENTICATION state.

2.  **GAME_HALL state:**
    * This is the main hall state.
    * **/list:** Acquires the room_lock, runs through the rooms to count players and sends the "3001" message.
    * **/enter <room_no>:** Acquires the room_lock to check the status of the target room.
        * If full (2 players) it sends "3013" and stays in GAME_HALL.
        * If empty (0 players) it adds the user to the room and sends "3011 Wait" and transitions its own state to WAITING.
        * If one player is waiting, it adds the user to the room, sends "3012 Game started" to both players in the room and transitions its own state to PLAYING.
    * **/exit:** Sends "4001 Bye bye" and breaks the loop, ends the thread.

3.  **WAITING state:**
    * In this state, the server thread is waiting for another player to join. The client's thread is blocked.
    * The "3012 Game started" message that moves this player to the PLAYING state is sent by the other player's thread (the one that just entered the room).
    * Also the case where the waiting user sends a /guess, moving its own state to PLAYING and processing the guess is handled.

4.  **PLAYING state:**
    * The thread only accepts /guess commands.
    * It calls self.process_guess() to handle the game logic.
    * After guess is processed, it checks if the room has been cleared. If yes, it transitions its own state to GAME_HALL.

c. GameServer.py - the game logic (process_guess)
----------------
This function finds game's outcome.

* It's called by player's thread when it receives a /guess command.
* It acquires the room_lock to safely update the rooms dictionary, storing the player's guess in their player dictionary.
* It then checks if both players in the room have a non "None" guess.
* If not, it releases the lock and waits for the other player.
* If both have guessed, it determines the outcome:
    * If guesses are the same, it's a tie. "3023" is sent to both players.
    * If guesses are different, it generates a random boolean, then sends "3021" to the winner and "3022" to the loser.
* Finally, after sending the results, it clears the room by setting self.rooms[room_number] = []. This is when both client threads to return to the GAME_HALL state.

d. GameServer.py - error handling
----------------
The server handles client disconnections at two key points:

1.  **recv block:** The main client_sock.recv(4096) call is within a try...except block. If a client disconnects this exception is caught. The code then acquires the room_lock, finds the room the player was in, notifies the other player that they are the winner ("3021"), and clears the room.
2.  **finally block:** A top level finally block ensures that regardless of how the thread exits, the client is removed from any room they were in and the opponent is notified. This prevents players from being stuck in a room.

e. GameClient.py - design with states
----------------
The client is single threaded and it uses some functions that create a state machine.

* **authenticate():** Loops until the server sends "1001".
* **game_hall():** The main command loop. It takes user input (/list, /enter, /exit) and sends it to the server. Based on the servers reply, it stays in this loop or calls another function:
    * If "3011", it calls waiting_in_room().
    * If "3012", it calls playing_loop().
    * If "4001", it returns False, ending the program.
* **waiting_in_room():** A simple, blocking loop that waits to recv_line(). When it receives "3012" (game start) or "3021" (opponent left), it calls the proper next state (playing_loop() or game_hall())
* **playing_loop():** A loop that prompts the user for a /guess. It sends the guess and waits for a reply. If the reply is game ending message: "3021", "3022", "3023", it calls game_hall() to return the user back to hall.
