ALTER TABLE rooms ADD problem_count INT NOT NULL
    CONSTRAINT df_rooms_problem_count DEFAULT 0;
GO
UPDATE r
SET problem_count = (SELECT COUNT(*) FROM room_problems rp WHERE rp.room_id = r.id)
FROM rooms r;