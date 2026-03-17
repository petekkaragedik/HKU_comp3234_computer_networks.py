import socket
import sys
import traceback

class GameClient:
    def __init__(self, server_host, server_port):
        self.server_host = server_host
        self.server_port = server_port
        self.sock = None
        self.state = "AUTHENTICATION" #the same states as the server program used

    def connect(self):
        #for establishing TCP connection with the server
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.server_host, self.server_port))
            return True
        except Exception:
            traceback.print_exc()
            return False

    def recv_line(self):
        try:
            data = self.sock.recv(4096)
            if not data:
                return None
            return data.decode('utf-8').rstrip('\n')
        except Exception:
            traceback.print_exc()
            return False
 
    def authenticate(self): #to authenticate users
        while self.state == "AUTHENTICATION":
            try:
                username = input("Please input your user name:\n").strip()
                password = input("Please input your password:\n").strip()
                msg = f"/login {username} {password}"
                try:
                    self.sock.send(msg.encode('utf-8'))
                except Exception:
                    traceback.print_exc()
                    return False
                response = self.recv_line()
                if response is None:
                    return False
                print(response)
                if response.startswith("1001"): #authentication successfull
                    self.state = "GAME_HALL"
                    return True
                elif response.startswith("1002"): #failed, must try again
                    continue
                else:
                    return False
            except Exception:
                traceback.print_exc()
                return False
        return True

    def game_hall(self): #for the game hall operations
        self.state = "GAME_HALL"
        try:
            while self.state == "GAME_HALL":
                cmd = input().strip()
                if not cmd:
                    continue
                if cmd == "/list" or cmd == "/exit" or (cmd.startswith("/enter ") and self._valid_enter(cmd)):
                    try:
                        self.sock.send(cmd.encode('utf-8'))
                    except Exception:
                        traceback.print_exc()
                        return False
                    response = self.recv_line()
                    if response is None:
                        return False
                    print(response)
                    if response.startswith("3011"): #wait in the room
                        return self.waiting_in_room()
                    elif response.startswith("3012"): #the game started!
                        return self.playing_loop()
                    elif response.startswith("4001"): #exit
                        return False
                    else:
                        #other response, stay in hall
                        continue
                else:
                    print("4002 Unrecognized message")
                    continue
        except Exception:
            traceback.print_exc()
            return False
        return True

    def _valid_enter(self, cmd):
        parts = cmd.split()
        if len(parts) != 2:
            return False
        try:
            n = int(parts[1])
            return True
        except Exception:
            traceback.print_exc()
            return False

    def waiting_in_room(self): #waiting state
        self.state = "WAITING"
        try:
            while True:
                response = self.recv_line()
                if response is None:
                    return False
                print(response)
                if response.startswith("3012"): #game started
                    return self.playing_loop()
                elif response.startswith("3021"): #you win bcs. opponent is gone
                    self.state = "GAME_HALL"
                    return self.game_hall()
                elif response.startswith("4002"):
                    continue
                else:
                    continue
        except Exception:
            traceback.print_exc()
            return False

    def playing_loop(self):
        self.state = "PLAYING"
        try:
            while True:
                cmd = input().strip()
                if not cmd:
                    continue
                parts = cmd.split()
                if len(parts) == 2 and parts[0] == "/guess" and parts[1].lower() in ("true", "false"):
                    try:
                        self.sock.send(f"/guess {parts[1].lower()}".encode('utf-8'))
                    except Exception:
                        traceback.print_exc()
                        return False
                    response = self.recv_line()
                    if response is None:
                        return False
                    print(response)
                    #if game ends
                    if response.startswith(("3021", "3022", "3023")):
                        self.state = "GAME_HALL"
                        return self.game_hall()
                    elif response.startswith("4002"): #rejected
                        continue
                    else:
                        continue
                else:
                    print("4002 Unrecognized message")
                    continue
        except Exception:
            traceback.print_exc()
            return False

    def run(self): #the main client loop
        if not self.connect():
            return
        try:
            if not self.authenticate(): #authentication state
                self.sock.close()
                print("Client ends")
                return
            ok = self.game_hall() #game hall state
        finally:
            try:
                if self.sock:
                    self.sock.close()
            except Exception:
                pass
            print("Client ends")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python GameClient.py <server_host> <server_port>")
        sys.exit(1)
    try:
        host = sys.argv[1]
        port = int(sys.argv[2])
    except Exception:
        print("Usage: python GameClient.py <server_host> <server_port>")
        sys.exit(1)

    client = GameClient(host, port)
    client.run()
