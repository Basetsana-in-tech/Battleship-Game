#Basetsana Rakumakoe
#30 April 2023
#program for creating a game and an interface for the game using PyQt5 
from PyQt5 import QtCore
import time
import sys  #sys: provides access to some variables used
import random #random: provides various functions that generate random values.
#import all sets of UI elements to create desktop applicantions from PyQt5
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
#a custom module that contains the GameClient class, which handles client-server communication for the game.
from GameClient import *

class GameLoop(QThread):         #inheritKance from Qthread and Gameclient class
    update_loop_signal = pyqtSignal(str)     #signal for thread
   ### main class connect to thread
   ### then connect signal to method
    def __init__(self):
        QThread.__init__(self) 
                 
       
    def run(self):
        while True:                           #loop for the messages
                msg = abs_widget.receive_message()
                if len(msg): 
                    self.update_loop_signal.emit(msg) #signals emits the messages
                else: break 
class Battleship(QWidget,GameClient):
    def __init__(self,parent=None):
        GameClient.__init__(self)
        QWidget.__init__(self, parent) 
        self.gen_score1 = 0
        self.cap_score1 = 0               
        self.setWindowTitle("BattleShip Game")
        
        self.setPalette(QPalette(QColor("#419399")))
        
       
        
        # the q labels and edit boxs
        self.label_server=QLabel('Enter server:')
        self.label_move= QLineEdit()
        self.label_moves=QLabel('Background Color:')
        self.edit_moves= QLineEdit()        
        self.label_message=QLabel('Massage from server:')
        self.label_board=QLabel('Game board:')
        self.label_player=QLabel('Current Player:')
        self.message_server=QLabel('no message yet')
        
        self.gen_score=QLabel('General Score:')
        self.cap_score=QLabel('Captain Score:')
        self.gen_label=QLabel(' ')
        self.cap_label=QLabel(' ')        
        self.player=QLabel(' ')
        #pictures
        pixmap = QPixmap('battleship.jpg') # constructor
        self.pic_label = QLabel() # QLabel to hold pixmap
        self.pic_label.setPixmap(pixmap) 
        
        pixmap1 = QPixmap('general.jpg') # constructor
        self.pic_player= QLabel() # QLabel to hold pixmap
        self.pic_player.setPixmap(pixmap1)  
        #bg colour
        self.combo2 = QComboBox()
        self.combo2.addItem("pink")
        self.combo2.addItem("gray")           
                
        #buttons 
        self.exit_button = QPushButton("Exit")
        self.connect_button = QPushButton("Connect")
        self.manual_button = QPushButton("Manual")
        self.play_button = QPushButton("Change")
        
        #button of board
        self.push1 = QPushButton()
        self.push1.setFixedSize(95,95)
        self.push2= QPushButton()
        self.push2.setFixedSize(95,95)
        self.push3 = QPushButton()
        self.push3.setFixedSize(95,95)
        self.push4= QPushButton()
        self.push4.setFixedSize(95,95)
        self.push5 = QPushButton()
        self.push5.setFixedSize(95,95)
        self.push6 = QPushButton()
        self.push6.setFixedSize(95,95)
        self.push7 = QPushButton()
        self.push7.setFixedSize(95,95)
        self.push8 = QPushButton()
        self.push8.setFixedSize(95,95)
        self.push9 = QPushButton()
        self.push9.setFixedSize(95,95)
        self.push10 = QPushButton()
        self.push10.setFixedSize(95,95)
        self.push11 = QPushButton()
        self.push11.setFixedSize(95,95)
        self.push12= QPushButton()
        self.push12.setFixedSize(95,95)
        self.push13= QPushButton()
        self.push13.setFixedSize(95,95)
        self.push14 = QPushButton()
        self.push14.setFixedSize(95,95)
        self.push15 = QPushButton()
        self.push15.setFixedSize(95,95)
        self.push16 = QPushButton()
        self.push16.setFixedSize(95,95)
        self.push17 = QPushButton()
        self.push17.setFixedSize(95,95)
        self.push18 = QPushButton()
        self.push18.setFixedSize(95,95)
        self.push19= QPushButton()
        self.push19.setFixedSize(95,95)
        self.push20 = QPushButton()
        self.push20.setFixedSize(95,95)
        self.push21 = QPushButton()
        self.push21.setFixedSize(95,95)
        self.push22 = QPushButton()
        self.push22.setFixedSize(95,95)
        self.push23= QPushButton()
        self.push23.setFixedSize(95,95)
        self.push24 = QPushButton()
        self.push24.setFixedSize(95,95)
        self.push25= QPushButton()
        self.push25.setFixedSize(95,95)
        self.push26 = QPushButton()
        self.push26.setFixedSize(95,95)
        self.push27 = QPushButton()
        self.push27.setFixedSize(95,95)
        self.push28 = QPushButton()
        self.push28.setFixedSize(95,95)
        self.push29 = QPushButton()
        self.push29.setFixedSize(95,95)
        self.push30 = QPushButton()
        self.push30.setFixedSize(95,95)
        self.push31 = QPushButton()
        self.push31.setFixedSize(95,95)
        self.push32 = QPushButton()
        self.push32.setFixedSize(95,95)
        self.push33 = QPushButton()
        self.push33.setFixedSize(95,95)
        self.push34 = QPushButton()
        self.push34.setFixedSize(95,95)
        self.push35 = QPushButton()
        self.push35.setFixedSize(95,95)
        self.push36 = QPushButton()
        self.push36.setFixedSize(95,95)
        
        
        #connection made here with buttons 
       
        
        hgroup=QHBoxLayout()# groupbox for the game board and manual of game
        groupbox=QGroupBox('Game Board')
        groupbox.setFont(QFont('Sanserif',15))
        hgroup.addWidget(groupbox)
        grid=QGridLayout()# grid layout for the game board
        grid.setSpacing(0)
        grid.setContentsMargins(0,0,0,0)
        grid.addWidget( self.push1 ,1,0)
        grid.addWidget(self.push2,1,1)
        grid.addWidget(self.push3,1,2)
        grid.addWidget(self.push4,1,3)
        grid.addWidget(self.push5,1,4)
        grid.addWidget(self.push6,1,5)
        grid.addWidget(self.push7,2,0)
        grid.addWidget(self.push8,2,1)
        grid.addWidget(self.push9,2,2)
        grid.addWidget(self.push10,2,3)
        grid.addWidget(self.push11,2,4)
        grid.addWidget(self.push12,2,5)
        grid.addWidget(self. push13,3,0)
        grid.addWidget(self.push14,3,1)
        grid.addWidget(self.push15,3,2)
        grid.addWidget(self.push16,3,3)
        grid.addWidget(self.push17,3,4)
        grid.addWidget(self.push18,3,5)
        grid.addWidget(self.push19,4,0)
        grid.addWidget(self.push20,4,1)
        grid.addWidget(self.push21,4,2)
        grid.addWidget(self.push22,4,3)
        grid.addWidget(self.push23 ,4,4)
        grid.addWidget(self.push24,4,5)
        grid.addWidget(self.push25,5,0)
        grid.addWidget(self.push26,5,1)
        grid.addWidget(self.push27,5,2)
        grid.addWidget(self.push28,5,3)
        grid.addWidget(self.push29,5,4)
        grid.addWidget(self.push30,5,5)
        grid.addWidget(self.push31,6,0)
        grid.addWidget(self.push32,6,1)
        grid.addWidget(self.push33,6,2)
        grid.addWidget(self.push34,6,3)
        grid.addWidget(self.push35,6,4)
        grid.addWidget(self.push36,6,5)
        #grid.addWidget(self.manual_button,7,0)
         
        
        groupbox.setLayout(grid)
        hgroup_widget=QWidget() #set the game board and manual into the border
        hgroup_widget.setLayout(hgroup)
        
        #groupbox for labels
        hgroup2=QHBoxLayout()# groupbox border for the connection labels for game
        groupbox2=QGroupBox('Connection')
        groupbox2.setFont(QFont('Sanserif',15))
        hgroup2.addWidget(groupbox2)        
        
        grid1=QGridLayout()
        grid1.addWidget(self.label_server,0,0)        
        grid1.addWidget(self.label_move,0,1)
        grid1.addWidget(self.label_moves,5,0)        
        grid1.addWidget(self.combo2,5,1)
        grid1.addWidget(self.play_button,6,1)
        grid1.addWidget(self.connect_button,1,1)
        grid1.addWidget(self.label_player,2,0)
        grid1.addWidget(self.player,2,1)
        grid1.addWidget(self.gen_score,3,0)
        grid1.addWidget(self.cap_score,4,0)
        grid1.addWidget(self.gen_label,3,1)
        grid1.addWidget(self.cap_label,4,1)        
        grid_widget1 = QWidget()
        grid_widget1.setLayout(grid1) 
        groupbox2.setLayout(grid1)
        hgroup_widget2=QWidget()
        hgroup_widget2.setLayout(hgroup2) #set the grid layout for connection into the border        
        
        #group box for message
        hgroup3=QHBoxLayout()# border for the message section of interface
        groupbox3=QGroupBox('Message')
        groupbox3.setFont(QFont('Sanserif',15))
        
        hgroup3.addWidget(groupbox3)        
        grid2=QVBoxLayout()
        grid2.addWidget(self.label_message) 
        self.list=QListWidget()
        grid2.addWidget(self.list)        
        grid2.addWidget(self.exit_button) 
        grid_widget2 = QWidget()
        grid_widget2.setLayout(grid2)
        
        groupbox3.setLayout(grid2)
        hgroup_widget3=QWidget()
        hgroup_widget3.setLayout(hgroup3) #sets the grid layout for message into the border       
        
        
         
        
        vbox = QVBoxLayout()# layout for the message section and connection section on interface
        vbox.addWidget(hgroup_widget2)
        vbox.addWidget(hgroup_widget3)
        vbox_widget = QWidget()
        vbox_widget.setLayout(vbox)          
        
        
        
        vbox1 = QVBoxLayout()# layout for the board with border and the picture
        vbox1.addWidget(self.pic_label)
        vbox1.addWidget(hgroup_widget)
        vbox_widget1 = QWidget()
        vbox_widget1.setLayout(vbox1)  
        
        hbox = QHBoxLayout()# layout combines the 2 vbox layout to set main layout        
        hbox.addWidget(vbox_widget1)
        hbox.addWidget(vbox_widget)
        self.setLayout(hbox) 
        
        self.game = GameLoop() 
        self.game.update_loop_signal.connect(self.handle_message)         
                
        self.exit_button.clicked.connect(self.exit)        
        # Connecting buttons to slots
        self.connect_button.clicked.connect(self.connect)        

        self.manual_button.clicked.connect(self.manual_message)

        #self.play_button.clicked.connect(self.move)
        self.play_button.clicked.connect(self.colour_change)
        #signal for buttons
        self.push1.clicked.connect(self.b_1) 
        self.push2.clicked.connect(self.b_2) 
        self.push3.clicked.connect(self.b_3) 
        self.push4.clicked.connect(self.b_4) 
        self.push5.clicked.connect(self.b_5) 
        self.push6.clicked.connect(self.b_6) 
        self.push7.clicked.connect(self.b_7) 
        self.push8.clicked.connect(self.b_8) 
        self.push9.clicked.connect(self.b_9) 
        self.push10.clicked.connect(self.b_10) 
        self.push11.clicked.connect(self.b_11) 
        self.push12.clicked.connect(self.b_12) 
        self.push13.clicked.connect(self.b_13) 
        self.push14.clicked.connect(self.b_14) 
        self.push15.clicked.connect(self.b_15) 
        self.push16.clicked.connect(self.b_16) 
        self.push17.clicked.connect(self.b_17) 
        self.push18.clicked.connect(self.b_18) 
        self.push19.clicked.connect(self.b_19) 
        self.push20.clicked.connect(self.b_20) 
        self.push21.clicked.connect(self.b_21) 
        self.push22.clicked.connect(self.b_22) 
        self.push23.clicked.connect(self.b_23) 
        self.push24.clicked.connect(self.b_24) 
        self.push25.clicked.connect(self.b_25) 
        self.push26.clicked.connect(self.b_26) 
        self.push27.clicked.connect(self.b_27) 
        self.push28.clicked.connect(self.b_28) 
        self.push29.clicked.connect(self.b_29) 
        self.push30.clicked.connect(self.b_30)
        self.push31.clicked.connect(self.b_31) 
        self.push32.clicked.connect(self.b_32) 
        self.push33.clicked.connect(self.b_33) 
        self.push34.clicked.connect(self.b_34) 
        self.push35.clicked.connect(self.b_35)
        self.push36.clicked.connect(self.b_36)
        # button list
        self.button_list = [[self.push1, self.push2, self.push3, self.push4, self.push5, self.push6],
                    [self.push7, self.push8, self.push9, self.push10, self.push11, self.push12],
                    [self.push13, self.push14, self.push15, self.push16, self.push17, self.push18],
                    [self.push19, self.push20, self.push21, self.push22, self.push23, self.push24],
                    [self.push25, self.push26, self.push27, self.push28, self.push29, self.push30],
                    [self.push31, self.push32, self.push33, self.push34, self.push35, self.push36]]        
        
     #methods for move played and send move to server   
    def b_1(self):
        self.send_message('0,0')
    def b_2(self):
        self.send_message('0,1')
    def b_3(self):
        self.send_message('0,2')
    def b_4(self):
        self.send_message('0,3')
    def b_5(self):
        self.send_message('0,4')
    def b_6(self):                    
        self.send_message('0,5')
    def b_7(self):
        self.send_message('1,0')
    def b_8(self):
        self.send_message('1,1')
    def b_9(self):
        self.send_message('1,2') 
    def b_10(self):
        self.send_message('1,3')
    def b_11(self):
        self.send_message('1,4')
    def b_12(self):
        self.send_message('1,5')
    def b_13(self):
        self.send_message('2,0')
    def b_14(self):
        self.send_message('2,1')
    def b_15(self):
        self.send_message('2,2')
    def b_16(self):
        self.send_message('2,3')
    def b_17(self):
        self.send_message('2,4')
    def b_18(self):
        self.send_message('2,5')
    def b_19(self):
        self.send_message('3,0')
    def b_20(self):
        self.send_message('3,1')
    def b_21(self):
        self.send_message('3,2')
    def b_22(self):
        self.send_message('3,3')
    def b_23(self):
        self.send_message('3,4')
    def b_24(self):
        self.send_message('3,5')
    def b_25(self):
        self.send_message('4,0')
    def b_26(self):
        self.send_message('4,1')
    def b_27(self):
        self.send_message('4,2')
    def b_28(self):
        self.send_message('4,3')
    def b_29(self):
        self.send_message('4,4')
    def b_30(self):
        self.send_message('4,5')
    def b_31(self):
        self.send_message('5,0')
    def b_32(self):
        self.send_message('5,1')
    def b_33(self):
        self.send_message('5,2')
    def b_34(self):
        self.send_message('5,3')
    def b_35(self):
        self.send_message('5,4')
    def b_36(self):
        self.send_message('5,5')
        
    def connect(self):#when connect is pressed
        try:
            abs_widget.connect_to_server(str(self.label_move.displayText()))
            self.list.addItem("Server Succesfully Connected\n")
            self.connect_button.setEnabled(False)
            self.game.start()
        except:
            self.list.addItem("Error connecting to server!\n")
            
    def exit(self):
        self.socket.close() 
    def handle_message(self,msg):#message method
                    
        self.message=msg.split(',')                  #the message is split where there is a, to get each part of message fro server
        if self.message[0]=='new game':
             #lets the client know this is a new game and prints the role of each client aswell as displaying the board to the clients
            self.list.addItem('this is a new game')
            self.list.addItem(self.message[1])
            self.player.setText(self.message[1])
        elif self.message[0]=='your move':
            self.list.addItem('its your turn to play \nenter move(0-5,0-5):')
            
                           
        elif self.message[0]=='opponents move' :  
            self.list.addItem('the other player is making their move, please wait.')
            
            
        elif self.message[0]=='valid move':
            self.list.addItem(msg)
            self.role=self.message[1]
            self.x=int(self.message[2])
            self.y=int(self.message[3])

            self.captain_score = int(self.message[4])
            self.general_score = int(self.message[5])
            #updating the role scores
          
            self.cap_label.setText( str(self.captain_score))
            self.gen_label.setText(str(self.general_score))            


            #updating character  label
           
            if self.role == 'C'  :
                if self.captain_score>self.cap_score1:
                    self.button_list[self.x][self.y].setIcon(QIcon('c_upper.png'))
                else:
                    self.button_list[self.x][self.y].setIcon(QIcon('c_lower.png'))
                
            elif self.role == 'G':
                if self.general_score>self.gen_score1:
                    self.button_list[self.x][self.y].setIcon(QIcon('g_upper.png')) 
                else:
                    self.button_list[self.x][self.y].setIcon(QIcon('g_lower.png'))  
            
           
            self.gen_score1 = self.general_score
            self.cap_score1 = self.captain_score           
        elif self.message[0]== "invalid move":
            self.list.addItem("Invalid Move")        
        
        elif self.message[0] == "game over":
            winner=str(self.message[1]) 
            #self.list.addItem('the winner is:',str(self.message[1]))# Gets the character from the message
            if winner == "G" or winner == "C":
            
                self.list.addItem("Game over! The winner is ")
                self.list.addItem(winner)
            else:
                self.list.addItem(" Game over! There's no winner, it's a tie.")
               
        elif self.message [0]== "play again":
            self.showdialog()
        elif self.message[0] == "exit game":
            self.list.addItem("Someone decided to exit the game.Game is about to exit.....")
            time.sleep(10)
            self.close() 
                           
  
       
                  
   
    def colour_change(self):
        colour = self.combo2.currentText()
        if colour == "pink":
            pink = QLabel()
            self.setPalette(QPalette(QColor("pink")))    # Sets a red backgound colour
        elif colour == "gray":
            gray = QLabel()
            self.setPalette(QPalette(QColor("DarkGray")))   # Sets a blue background colour
        
          
            
       
        # lets the threading start once the ip has been inputed
            
    def clear_board(self):
        self.board = [x[:] for x in [[' ']*6]*6]        
   
                    
    
    def manual_message(self):#when manual is pressed
                print('The manual button was clicked')
                
           
    def showdialog(self):
        msg = QMessageBox()
        msg.setWindowTitle("Battleship Game")
        msg.setWindowIcon(QIcon("Battleship"))
        msg.setIcon(QMessageBox.Question)
        msg.setText("Do You Want To Play Again?")
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg.buttonClicked.connect(self.message_button)
        
        retval = msg.exec_()
    
    
    def message_button(self,reply):
        reply = str(reply.text())
        reply = reply[1].lower()
        self.send_message(reply)
        if reply == "y": self.clear_board()        
       
      
    


    def play_loop(self):  #to send message to server
        while True:
            msg = self.receive_message()
            if len(msg): self.handle_message(msg)
            else: break
   

        
        
       
app = QApplication(sys.argv)
abs_widget =Battleship()           
def main():
     
    abs_widget.show()
    sys.exit(app.exec_()) 
if __name__ == "__main__":    
    main()        
 
      