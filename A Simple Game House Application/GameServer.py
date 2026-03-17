import socket
import threading
import sys
import traceback
import random

class GameServer:
    def __init__(self, port, userinfo_path, num_rooms=10):
        self.port = port
        self.userinfo_path = userinfo_path
        self.users = {} #dictionary to store user info
        self.num_rooms = num_rooms
        self.rooms = {i: [] for i in range(1, self.num_rooms + 1)}  #dictionay to store room info
        self.room_lock = threading.Lock() #locking for safe room acces from threads
        self.client_sockets = {} #i will map username to socket
        self.load_users() #for loading user info from txt

    def load_users(self):
        try:
            with open(self.userinfo_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and ':' in line:
                        u, p = line.split(':', 1)
                        self.users[u] = p
        except Exception as e:
            print(f"Error loading user file: {e}")
            traceback.print_exc()
            sys.exit(1)

    def start(self): #start server and listen
        try:
            serv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            serv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            serv.bind(('', self.port))
            serv.listen(5)
            while True:
                client_sock, addr = serv.accept()
                t = threading.Thread(target=self.handle_client, args=(client_sock, addr))
                t.daemon = True
                t.start()
        except Exception as e:
            print(f"Server error: {e}")
            traceback.print_exc()

    def handle_client(self, client_sock, addr): #to handle communication with a client
        username = None
        state = "AUTHENTICATION"
        #i am creating states: AUTHENTICATION, GAME_HALL, WAITING, PLAYING
        current_room = None
        try:
            while True: #recieve message
                try:
                    data = client_sock.recv(4096)
                    if not data:
                        break
                    data = data.decode('utf-8').strip()
                except (ConnectionResetError, BrokenPipeError, OSError):
                    with self.room_lock:
                        for rnum, plist in self.rooms.items():
                            for p in plist:
                                if p['socket'] == client_sock:
                                    others = [x for x in plist if x['socket'] != client_sock]
                                    for o in others:
                                        try:
                                            o['socket'].sendall("3021 You are the winner\n".encode('utf-8'))
                                        except Exception:
                                            pass
                                    self.rooms[rnum] = []
                                    break
                    break
                #cheking if game ended while waiting, if room empty game over return to hall
                with self.room_lock:
                    if (state == "PLAYING" or state == "WAITING") and current_room and len(self.rooms.get(current_room, [])) == 0:
                        state = "GAME_HALL"
                        current_room = None
                if state == "AUTHENTICATION":
                    if data.startswith("/login "):
                        parts = data.split()
                        if len(parts) == 3:
                            user = parts[1]
                            pwd = parts[2]
                            if user in self.users and self.users[user] == pwd:
                                username = user
                                with self.room_lock:
                                    self.client_sockets[username] = client_sock
                                client_sock.send("1001 Authentication successful\n".encode('utf-8'))
                                state = "GAME_HALL"
                            else:
                                client_sock.send("1002 Authentication failed\n".encode('utf-8'))
                        else:
                            client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                    else:
                        client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                elif state == "GAME_HALL":
                    if data == "/list":
                        #query room status
                        with self.room_lock:
                            room_status = f"3001 {self.num_rooms}"
                            for i in range(1, self.num_rooms + 1):
                                room_status += f" {len(self.rooms[i])}"
                        client_sock.send(f"{room_status}\n".encode('utf-8'))
                    elif data.startswith("/enter "):
                        parts = data.split()
                        if len(parts) == 2:
                            try:
                                rnum = int(parts[1])
                            except Exception:
                                client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                                continue
                            #now have to check if this room no is valid
                            if rnum < 1 or rnum > self.num_rooms:
                                client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                                continue
                            with self.room_lock: #checking if this room is full 
                                if len(self.rooms[rnum]) >= 2:
                                    client_sock.send("3013 The room is full\n".encode('utf-8'))
                                elif len(self.rooms[rnum]) == 0: #you are the first, have to wait
                                    self.rooms[rnum].append({'username': username, 'socket': client_sock, 'guess': None})
                                    current_room = rnum
                                    state = "WAITING"
                                    client_sock.send("3011 Wait\n".encode('utf-8'))
                                else:
                                    self.rooms[rnum].append({'username': username, 'socket': client_sock, 'guess': None})
                                    current_room = rnum
                                    state = "PLAYING"
                                    # notify both
                                    for p in list(self.rooms[rnum]):
                                        try:
                                            p['socket'].send("3012 Game started. Please guess true or false\n".encode('utf-8'))
                                        except Exception:
                                            pass
                        else:
                            client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                    elif data == "/exit":
                        client_sock.send("4001 Bye bye\n".encode('utf-8'))
                        break
                    else:
                        client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                elif state == "WAITING":
                    #waiting player gets game start message from the other thread
                    #this will go to PLAYING state when the other player joins
                    if data.startswith("/guess "):
                        state = "PLAYING"
                        self.process_guess(data, username, current_room)
                        #must return to game hall
                        with self.room_lock:
                            if current_room and len(self.rooms[current_room]) == 0:
                                state = "GAME_HALL"
                                current_room = None
                    else:
                        client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                        continue
                elif state == "PLAYING":
                    if data.startswith("/guess "):
                        self.process_guess(data, username, current_room)
                        with self.room_lock:
                            if current_room and len(self.rooms[current_room]) == 0:
                                #must return to game hall
                                state = "GAME_HALL"
                                current_room = None
                    elif data == "/exit":
                        client_sock.send("4001 Bye bye\n".encode('utf-8'))
                        break
                    else:
                        client_sock.send("4002 Unrecognized message\n".encode('utf-8'))
                        continue

        except Exception:
            pass
        finally: #the situation when client disconnects
            with self.room_lock:
                if current_room and current_room in self.rooms:
                    #rm this user from room list if present find other and notify she won
                    other = None
                    newlist = []
                    for p in self.rooms[current_room]:
                        if p['socket'] == client_sock or p['username'] == username:
                            continue
                        else:
                            newlist.append(p)
                            other = p
                    self.rooms[current_room] = newlist
                    if other:
                        try:
                            other['socket'].send("3021 You are the winner\n".encode('utf-8'))
                        except Exception:
                            pass
                        self.rooms[current_room] = []
            if username and username in self.client_sockets:
                del self.client_sockets[username]
            try:
                client_sock.close()
            except Exception:
                pass

    def process_guess(self, data, username, room_number):
        #this func is to process a players guess and find the outcome
        parts = data.split()
        if len(parts) != 2 or parts[1] not in ('true', 'false'):
            sock = None
            with self.room_lock:
                for p in self.rooms.get(room_number, []):
                    if p['username'] == username:
                        sock = p['socket']
                        break
            if sock:
                try:
                    sock.send("4002 Unrecognized message\n".encode('utf-8'))
                except Exception:
                    pass
            return

        guess = parts[1]
        with self.room_lock:
            for p in self.rooms.get(room_number, []):
                if p['username'] == username:
                    p['guess'] = guess
                    break
            #we have guess from both players
            if len(self.rooms.get(room_number, [])) == 2:
                p1, p2 = self.rooms[room_number][0], self.rooms[room_number][1]
                if p1.get('guess') is None or p2.get('guess') is None:
                    # not both guessed yet have to wait
                    return
                #both have guess
                if p1['guess'] == p2['guess']: #there's a tie
                    try:
                        p1['socket'].send("3023 The result is a tie\n".encode('utf-8'))
                    except Exception:
                        pass
                    try:
                        p2['socket'].send("3023 The result is a tie\n".encode('utf-8'))
                    except Exception:
                        pass
                else:
                    rnd = random.choice(['true', 'false'])
                    if p1['guess'] == rnd: #player 1 wins
                        try:
                            p1['socket'].send("3021 You are the winner\n".encode('utf-8'))
                        except Exception:
                            pass
                        try:
                            p2['socket'].send("3022 You lost this game\n".encode('utf-8'))
                        except Exception:
                            pass
                    else: #player 2 wins
                        try:
                            p2['socket'].send("3021 You are the winner\n".encode('utf-8'))
                        except Exception:
                            pass
                        try:
                            p1['socket'].send("3022 You lost this game\n".encode('utf-8'))
                        except Exception:
                            pass
                #clearing room
                self.rooms[room_number] = []

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python GameServer.py <port> <UserInfo.txt>")
        sys.exit(1)
    try:
        port = int(sys.argv[1])
        userinfo = sys.argv[2]
        server = GameServer(port, userinfo, num_rooms=10)
        server.start()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
