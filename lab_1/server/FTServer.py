#!/usr/bin/python3

import socket
import sys

def main(argv):
    # get port number from argv
    try:
        server_port = int(argv[1])
    except:
        print("Invalid port number!")
        sys.exit(1)
    # create socket and bind
    try:
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.bind(("", server_port))
        server_socket.listen(5) #i included it inside the try block just in case any error occurs with listen too
    except socket.error as emsg:
        print("Socket error: ", emsg)
        sys.exit(1)
    
    print("The server is ready to receive")
    
    while True:
        # accept new connection
        try:
            conn, address = server_socket.accept() #conn is the socket
            print("Connection established. Here is the remote peer info: ", address)
        except socket.error as emsg:
            print("Accept error: ", emsg)
            continue
        # receive file name/size message from client
        try:
            initial_msg = conn.recv(1024).decode("ascii")
        #use Python string split function to retrieve file name and file size from the received message
            fname, filesize = initial_msg.split(":")
            filesize = int(filesize)
            print("Open a file with name \'%s\' with size %s bytes" % (fname, filesize))
        except Exception as e:
            print ("Receive/parse error: ", e)
            conn.close()
            continue
        #create a new file with fname
        try:
            fd = open(fname, "wb") #writing in binary mode since we transfer bytes(of a file) here not text or etc. /also read binary used in client program
        except Exception as e:
            print("Error while opening file: ", e)
            conn.close()
            continue
            
        remaining = int(filesize) #how many left to receive

        conn.send(b"OK")

        print("Start receiving . . .")
        while remaining > 0:
            # receive the file content into rmsg and write into the file
            try:
                rmsg = conn.recv(1000)
            except socket.error as emsg:
                print("Receive error: ", emsg)
                break
            if not rmsg: #if nothing received
                print("Connection closed unexpectedly")
                break
            fd.write(rmsg)
            remaining -= len(rmsg)

        print("[Completed]")
        fd.close()
        conn.close()
        
    server_socket.close()
    

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python3 FTServer.py <Server_port>")
        sys.exit(1)
    main(sys.argv)
