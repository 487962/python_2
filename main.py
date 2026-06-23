import sys
import random
import pygame

BOARD_SIZE = 8
CELL_SIZE = 50
BOARD_PIXEL_SIZE = BOARD_SIZE * CELL_SIZE
MARGIN_LEFT = 30
MARGIN_TOP = 50
SIDE_WIDTH = 230
WINDOW_WIDTH = MARGIN_LEFT * 2 + BOARD_PIXEL_SIZE + SIDE_WIDTH
WINDOW_HEIGHT = MARGIN_TOP + BOARD_PIXEL_SIZE + 40

FPS = 60

EMPTY = 0
ROTATE_BLOCK = 6
COLOR_LIST = [1, 2, 3, 4, 5]

COLOR_TABLE = {
    1: (231, 76, 60),
    2: (52, 152, 219),
    3: (46, 204, 113),
    4: (241, 196, 15),
    5: (155, 89, 182),
    ROTATE_BLOCK: (44, 62, 80),
}

BACKGROUND_COLOR = (250, 245, 230)
LINE_COLOR = (218, 212, 195)
TEXT_COLOR = (45, 45, 45)

ROTATE_TIME = 60_000  # 1분마다 자동 회전
SPECIAL_CHANCE = 0.12

FALL_SPEED = 550
FAST_FALL_SPEED = 55

CLEAR_TIME = 320
BANNER_TIME = 900

DIRECTION = {0: (-1, 0), 1: (0, 1), 2: (1, 0), 3: (0, -1)}


class Board:
    def __init__(self, board_size=BOARD_SIZE):
        self.board_size = board_size
        self.cells = [[EMPTY] * board_size for _ in range(board_size)]

    def in_bounds(self, row, col):
        return 0 <= row < self.board_size and 0 <= col < self.board_size

    def is_empty(self, row, col):
        return self.in_bounds(row, col) and self.cells[row][col] == EMPTY

    def set(self, row, col, value):
        self.cells[row][col] = value

    def get(self, row, col):
        return self.cells[row][col]

    def apply_gravity(self):
        size = self.board_size
        moved = False
        for col in range(size):
            col_values = [
                self.cells[row][col]
                for row in range(size)
                if self.cells[row][col] != EMPTY
            ]
            new_col = [EMPTY] * (size - len(col_values)) + col_values
            for row in range(size):
                if self.cells[row][col] != new_col[row]:
                    moved = True
                self.cells[row][col] = new_col[row]
        return moved

    def find_matches(self):
        size = self.board_size
        visited = [[False] * size for _ in range(size)]
        cells_to_clear = set()
        rotate_block_popped = False

        for row in range(size):
            for col in range(size):
                if visited[row][col] or self.cells[row][col] in (EMPTY, ROTATE_BLOCK):
                    continue
                color = self.cells[row][col]
                stack = [(row, col)]
                visited[row][col] = True
                group = []
                while stack:
                    cur_row, cur_col = stack.pop()
                    group.append((cur_row, cur_col))
                    for d_row, d_col in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        next_row, next_col = cur_row + d_row, cur_col + d_col
                        if (
                            self.in_bounds(next_row, next_col)
                            and not visited[next_row][next_col]
                            and self.cells[next_row][next_col] == color
                        ):
                            visited[next_row][next_col] = True
                            stack.append((next_row, next_col))

                if len(group) >= 4:
                    cells_to_clear.update(group)
                    for cur_row, cur_col in group:
                        for d_row, d_col in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            next_row, next_col = cur_row + d_row, cur_col + d_col
                            if (
                                self.in_bounds(next_row, next_col)
                                and self.cells[next_row][next_col] == ROTATE_BLOCK
                                and (next_row, next_col) not in cells_to_clear
                            ):
                                cells_to_clear.add((next_row, next_col))
                                rotate_block_popped = True

        return cells_to_clear, rotate_block_popped

    def clear_cells(self, cell_list):
        for row, col in cell_list:
            self.cells[row][col] = EMPTY

    def rotate_90(self):
        size = self.board_size
        new_cells = [[EMPTY] * size for _ in range(size)]
        for row in range(size):
            for col in range(size):
                new_cells[size - 1 - col][row] = self.cells[row][col]
        self.cells = new_cells


class Game:
    # 메모용 phase 목록
    STATE_LIST = (
        "fall",
        "gravity",
        "match",
        "clearing",
        "rotate_check",
        "rotate_banner",
        "spawn",
        "gameover",
    )

    def __init__(self):
        self.board = Board()
        self.score = 0
        self.combo_count = 0
        self.cells_to_remove = set()
        self.clear_timer = 0
        self.banner_timer = 0
        self.need_rotate = False
        self.fall_timer = 0
        self.rotate_timer = 0
        self.next_pair = self._make_pair()
        self.game_state = "spawn"
        self.is_game_over = False
        self.axis_row = self.axis_col = 0
        self.rotate_state = 0
        self.main_color = self.sub_color = 1

    def _make_pair(self):
        if random.random() < SPECIAL_CHANCE:
            colors = [random.choice(COLOR_LIST), random.choice(COLOR_LIST)]
            colors[random.randint(0, 1)] = ROTATE_BLOCK
            return tuple(colors)
        return (random.choice(COLOR_LIST), random.choice(COLOR_LIST))

    def _sub_pos(self):
        d_row, d_col = DIRECTION[self.rotate_state]
        return self.axis_row + d_row, self.axis_col + d_col

    def can_occupy(self, row, col):
        if col < 0 or col >= BOARD_SIZE or row >= BOARD_SIZE:
            return False
        if row < 0:
            return True  # 보드 위쪽은 아직 안보이는 영역이라 그냥 허용
        return self.board.is_empty(row, col)

    def spawn_piece(self):
        self.axis_row, self.axis_col = 1, BOARD_SIZE // 2
        self.rotate_state = 0
        self.main_color, self.sub_color = self.next_pair
        self.next_pair = self._make_pair()
        self.fall_timer = 0

        sub_row, sub_col = self._sub_pos()
        if not self.board.is_empty(
            self.axis_row, self.axis_col
        ) or not self.board.is_empty(sub_row, sub_col):
            self.is_game_over = True
            self.game_state = "gameover"
        else:
            self.game_state = "fall"

    def try_move(self, direction):
        if self.game_state != "fall":
            return
        sub_row, sub_col = self._sub_pos()
        new_axis_col, new_sub_col = self.axis_col + direction, sub_col + direction
        if self.can_occupy(self.axis_row, new_axis_col) and self.can_occupy(
            sub_row, new_sub_col
        ):
            self.axis_col = new_axis_col

    def try_rotate(self, direction):
        if self.game_state != "fall":
            return
        new_state = (self.rotate_state + direction) % 4
        d_row, d_col = DIRECTION[new_state]
        for kick in (0, -1, 1):
            new_axis_col = self.axis_col + kick
            new_sub_row, new_sub_col = self.axis_row + d_row, new_axis_col + d_col
            if self.can_occupy(self.axis_row, new_axis_col) and self.can_occupy(
                new_sub_row, new_sub_col
            ):
                self.axis_col = new_axis_col
                self.rotate_state = new_state
                return

    def hard_drop(self):
        if self.game_state != "fall":
            return
        while True:
            sub_row, sub_col = self._sub_pos()
            if self.can_occupy(self.axis_row + 1, self.axis_col) and self.can_occupy(
                sub_row + 1, sub_col
            ):
                self.axis_row += 1
            else:
                break
        self.lock_piece()

    def lock_piece(self):
        sub_row, sub_col = self._sub_pos()
        overflow = False
        for row, col, color in (
            (self.axis_row, self.axis_col, self.main_color),
            (sub_row, sub_col, self.sub_color),
        ):
            if row < 0:
                overflow = True
            else:
                self.board.set(row, col, color)

        if overflow:
            self.is_game_over = True
            self.game_state = "gameover"
        else:
            self.combo_count = 0
            self.game_state = "gravity"

    def update(self, dt, keys):
        self.rotate_timer += dt

        if self.game_state == "fall":
            interval = FAST_FALL_SPEED if keys[pygame.K_DOWN] else FALL_SPEED
            self.fall_timer += dt
            if self.fall_timer >= interval:
                self.fall_timer = 0
                sub_row, sub_col = self._sub_pos()
                if self.can_occupy(
                    self.axis_row + 1, self.axis_col
                ) and self.can_occupy(sub_row + 1, sub_col):
                    self.axis_row += 1
                else:
                    self.lock_piece()

        elif self.game_state == "gravity":
            self.board.apply_gravity()
            self.game_state = "match"

        elif self.game_state == "match":
            matched_cells, rotate_block_popped = self.board.find_matches()
            if matched_cells:
                self.cells_to_remove = matched_cells
                self.clear_timer = 0
                self.combo_count += 1
                self.score += len(matched_cells) * 10 * self.combo_count
                # print("chain:", self.combo_count, "score:", self.score)  # 디버그용
                if rotate_block_popped:
                    self.need_rotate = True
                self.game_state = "clearing"
            else:
                self.game_state = "rotate_check"

        elif self.game_state == "clearing":
            self.clear_timer += dt
            if self.clear_timer >= CLEAR_TIME:
                self.board.clear_cells(self.cells_to_remove)
                self.cells_to_remove = set()
                self.game_state = "gravity"

        elif self.game_state == "rotate_check":
            time_is_up = self.rotate_timer >= ROTATE_TIME
            if self.need_rotate or time_is_up:
                self.board.rotate_90()
                self.need_rotate = False
                self.rotate_timer = 0
                self.banner_timer = 0
                self.game_state = "rotate_banner"
            else:
                self.game_state = "spawn"

        elif self.game_state == "rotate_banner":
            self.banner_timer += dt
            if self.banner_timer >= BANNER_TIME:
                self.game_state = "gravity"

        elif self.game_state == "spawn":
            self.spawn_piece()


def cell_rect(row, col):
    return pygame.Rect(
        MARGIN_LEFT + col * CELL_SIZE,
        MARGIN_TOP + row * CELL_SIZE,
        CELL_SIZE,
        CELL_SIZE,
    )


def draw_puyo(surface, row, col, color, highlight=False):
    rect = cell_rect(row, col)
    center_x, center_y = rect.center
    radius = CELL_SIZE // 2 - 4
    pygame.draw.circle(surface, COLOR_TABLE[color], (center_x, center_y), radius)
    if color == ROTATE_BLOCK:
        pygame.draw.circle(
            surface, (255, 255, 255), (center_x, center_y), radius - 7, 2
        )
        pygame.draw.arc(surface, (255, 255, 255), rect.inflate(-16, -16), 0.6, 5.4, 3)
    if highlight:
        pygame.draw.circle(surface, (255, 255, 255), (center_x, center_y), radius, 4)


def draw(screen, game, font, big_font):
    screen.fill(BACKGROUND_COLOR)

    board_rect = pygame.Rect(
        MARGIN_LEFT, MARGIN_TOP, BOARD_PIXEL_SIZE, BOARD_PIXEL_SIZE
    )
    pygame.draw.rect(screen, (255, 255, 255), board_rect)
    for i in range(BOARD_SIZE + 1):
        pygame.draw.line(
            screen,
            LINE_COLOR,
            (MARGIN_LEFT, MARGIN_TOP + i * CELL_SIZE),
            (MARGIN_LEFT + BOARD_PIXEL_SIZE, MARGIN_TOP + i * CELL_SIZE),
        )
        pygame.draw.line(
            screen,
            LINE_COLOR,
            (MARGIN_LEFT + i * CELL_SIZE, MARGIN_TOP),
            (MARGIN_LEFT + i * CELL_SIZE, MARGIN_TOP + BOARD_PIXEL_SIZE),
        )
    pygame.draw.rect(screen, (70, 70, 70), board_rect, 3)

    for row in range(BOARD_SIZE):
        for col in range(BOARD_SIZE):
            value = game.board.get(row, col)
            if value != EMPTY:
                draw_puyo(
                    screen,
                    row,
                    col,
                    value,
                    highlight=(row, col) in game.cells_to_remove,
                )

    if game.game_state == "fall":
        sub_row, sub_col = game._sub_pos()
        if game.axis_row >= 0:
            draw_puyo(screen, game.axis_row, game.axis_col, game.main_color)
        if sub_row >= 0:
            draw_puyo(screen, sub_row, sub_col, game.sub_color)

    side_x = MARGIN_LEFT + BOARD_PIXEL_SIZE + 30
    screen.blit(font.render("SCORE", True, TEXT_COLOR), (side_x, MARGIN_TOP))
    screen.blit(
        big_font.render(str(game.score), True, TEXT_COLOR), (side_x, MARGIN_TOP + 26)
    )

    if game.combo_count > 1:
        screen.blit(
            font.render(f"{game.combo_count} CHAIN!", True, (214, 48, 49)),
            (side_x, MARGIN_TOP + 72),
        )

    screen.blit(font.render("NEXT", True, TEXT_COLOR), (side_x, MARGIN_TOP + 110))
    next_color_1, next_color_2 = game.next_pair
    pygame.draw.circle(
        screen, COLOR_TABLE[next_color_1], (side_x + 24, MARGIN_TOP + 150), 18
    )
    pygame.draw.circle(
        screen, COLOR_TABLE[next_color_2], (side_x + 24, MARGIN_TOP + 192), 18
    )

    seconds_left = max(0, (ROTATE_TIME - game.rotate_timer) // 1000)
    screen.blit(
        font.render("Field rotates in:", True, TEXT_COLOR), (side_x, MARGIN_TOP + 232)
    )
    screen.blit(
        big_font.render(f"{seconds_left}s", True, (44, 62, 80)),
        (side_x, MARGIN_TOP + 258),
    )

    control_list = [
        "<-/-> Move",
        "Up/Z Rotate CW",
        "X  Rotate CCW",
        "Down  Soft drop",
        "Space Hard drop",
    ]
    for index, text in enumerate(control_list):
        screen.blit(
            font.render(text, True, (130, 130, 130)),
            (side_x, MARGIN_TOP + 310 + index * 22),
        )

    if game.game_state == "rotate_banner":
        banner = big_font.render("*** FIELD ROTATES! ***", True, (200, 30, 30))
        screen.blit(
            banner,
            banner.get_rect(
                center=(
                    MARGIN_LEFT + BOARD_PIXEL_SIZE // 2,
                    MARGIN_TOP + BOARD_PIXEL_SIZE // 2,
                )
            ),
        )

    if game.game_state == "gameover":
        overlay = pygame.Surface((BOARD_PIXEL_SIZE, BOARD_PIXEL_SIZE), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        screen.blit(overlay, (MARGIN_LEFT, MARGIN_TOP))
        message = big_font.render("GAME OVER", True, (255, 255, 255))
        screen.blit(
            message,
            message.get_rect(
                center=(
                    MARGIN_LEFT + BOARD_PIXEL_SIZE // 2,
                    MARGIN_TOP + BOARD_PIXEL_SIZE // 2 - 18,
                )
            ),
        )
        message_2 = font.render("Press R to restart", True, (255, 255, 255))
        screen.blit(
            message_2,
            message_2.get_rect(
                center=(
                    MARGIN_LEFT + BOARD_PIXEL_SIZE // 2,
                    MARGIN_TOP + BOARD_PIXEL_SIZE // 2 + 20,
                )
            ),
        )


def main():
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Inception Puyo - 인셉션 뿌요")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 20)
    big_font = pygame.font.SysFont("arial", 30, bold=True)

    game = Game()
    running = True
    while running:
        dt = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if game.game_state == "gameover":
                    if event.key == pygame.K_r:
                        game = Game()
                    continue
                if event.key == pygame.K_LEFT:
                    game.try_move(-1)
                elif event.key == pygame.K_RIGHT:
                    game.try_move(1)
                elif event.key in (pygame.K_UP, pygame.K_z):
                    game.try_rotate(1)
                elif event.key == pygame.K_x:
                    game.try_rotate(-1)
                elif event.key == pygame.K_SPACE:
                    game.hard_drop()

        if game.game_state != "gameover":
            keys = pygame.key.get_pressed()
            game.update(dt, keys)

        draw(screen, game, font, big_font)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
